import uuid

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.core.signing import BadSignature, SignatureExpired
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import MAX_OPTIONS, MIN_OPTIONS, PollCreateForm
from .models import Option, Poll, Vote

POLLS_PER_PAGE = 10
VOTER_COOKIE_NAME = "voter_token"
VOTER_COOKIE_SALT = "polls.voter_token"
VOTER_COOKIE_MAX_AGE = 365 * 24 * 60 * 60  # 1 year
ALREADY_VOTED_MESSAGE = "Bu ankete zaten oy verdin."


def _get_voter_token(request) -> uuid.UUID | None:
    raw = request.get_signed_cookie(
        VOTER_COOKIE_NAME,
        default=None,
        salt=VOTER_COOKIE_SALT,
        max_age=VOTER_COOKIE_MAX_AGE,
    )
    if not raw:
        return None
    try:
        return uuid.UUID(str(raw))
    except (ValueError, TypeError, BadSignature, SignatureExpired):
        return None


def _read_voter_token_safe(request) -> uuid.UUID | None:
    try:
        return _get_voter_token(request)
    except (BadSignature, SignatureExpired):
        return None


def _set_voter_cookie(response, token: uuid.UUID) -> None:
    response.set_signed_cookie(
        VOTER_COOKIE_NAME,
        str(token),
        salt=VOTER_COOKIE_SALT,
        max_age=VOTER_COOKIE_MAX_AGE,
        httponly=True,
        samesite="Lax",
        secure=not settings.DEBUG,
    )


def _get_existing_vote(poll: Poll, user, voter_token: uuid.UUID | None) -> Vote | None:
    filters = Q()
    has_filter = False
    if user.is_authenticated:
        filters |= Q(user=user)
        has_filter = True
    if voter_token is not None:
        filters |= Q(voter_token=voter_token)
        has_filter = True
    if not has_filter:
        return None
    return Vote.objects.filter(poll=poll).filter(filters).first()


def _build_results(poll: Poll, selected_option_id: int | None = None) -> tuple[list[dict], int]:
    options = list(
        poll.options.annotate(vote_count=Count("votes")).order_by("position")
    )
    total_votes = sum(opt.vote_count for opt in options)
    results = []
    for opt in options:
        percent = round((opt.vote_count / total_votes) * 100) if total_votes > 0 else 0
        results.append(
            {
                "id": opt.pk,
                "position": opt.position,
                "text": opt.text,
                "votes": opt.vote_count,
                "percent": percent,
                "is_selected": selected_option_id == opt.pk,
            }
        )
    return results, total_votes


def _wants_json(request) -> bool:
    accept = request.headers.get("Accept", "")
    return "application/json" in accept or request.headers.get("X-Requested-With") == "fetch"


@require_GET
def poll_list(request):
    queryset = (
        Poll.objects.select_related("owner")
        .prefetch_related("options")
        .annotate(total_votes=Count("votes"))
        .order_by("-created_at", "-id")
    )
    paginator = Paginator(queryset, POLLS_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get("sayfa"))
    return render(request, "polls/poll_list.html", {"page_obj": page_obj})


@require_GET
def poll_detail(request, pk: int):
    poll = get_object_or_404(
        Poll.objects.select_related("owner").prefetch_related("options"),
        pk=pk,
    )
    voter_token = _read_voter_token_safe(request)
    existing_vote = _get_existing_vote(poll, request.user, voter_token)
    is_owner = request.user.is_authenticated and request.user.pk == poll.owner_id
    has_voted = existing_vote is not None
    show_results = has_voted or is_owner
    can_vote = not has_voted

    context = {
        "poll": poll,
        "share_url": request.build_absolute_uri(request.path),
        "is_owner": is_owner,
        "has_voted": has_voted,
        "can_vote": can_vote,
        "show_results": show_results,
    }
    if show_results:
        selected_option_id = existing_vote.option_id if existing_vote else None
        results, total_votes = _build_results(poll, selected_option_id=selected_option_id)
        context["results"] = results
        context["total_votes"] = total_votes

    return render(request, "polls/poll_detail.html", context)


@require_POST
def poll_vote(request, pk: int):
    poll = get_object_or_404(Poll, pk=pk)
    wants_json = _wants_json(request)
    voter_token = _read_voter_token_safe(request)
    should_set_cookie = False

    existing_vote = _get_existing_vote(poll, request.user, voter_token)
    if existing_vote is not None:
        if wants_json:
            results, total_votes = _build_results(
                poll, selected_option_id=existing_vote.option_id
            )
            return JsonResponse(
                {
                    "ok": False,
                    "error": ALREADY_VOTED_MESSAGE,
                    "results": results,
                    "total_votes": total_votes,
                    "selected_option_id": existing_vote.option_id,
                },
                status=409,
            )
        messages.info(request, ALREADY_VOTED_MESSAGE)
        return redirect("polls:detail", pk=poll.pk)

    raw_option_id = request.POST.get("option", "").strip()
    try:
        option_id = int(raw_option_id)
    except (ValueError, TypeError):
        error_msg = "Geçerli bir seçenek seçmelisin."
        if wants_json:
            return JsonResponse({"ok": False, "error": error_msg}, status=400)
        messages.error(request, error_msg)
        return redirect("polls:detail", pk=poll.pk)

    option = Option.objects.filter(pk=option_id, poll=poll).first()
    if option is None:
        error_msg = "Seçilen seçenek bu ankete ait değil."
        if wants_json:
            return JsonResponse({"ok": False, "error": error_msg}, status=400)
        messages.error(request, error_msg)
        return redirect("polls:detail", pk=poll.pk)

    if voter_token is None:
        voter_token = uuid.uuid4()
        should_set_cookie = True

    try:
        with transaction.atomic():
            vote = Vote.objects.create(
                poll=poll,
                option=option,
                user=request.user if request.user.is_authenticated else None,
                voter_token=voter_token,
            )
    except IntegrityError:
        existing = _get_existing_vote(poll, request.user, voter_token)
        if wants_json:
            payload = {"ok": False, "error": ALREADY_VOTED_MESSAGE}
            if existing is not None:
                results, total_votes = _build_results(
                    poll, selected_option_id=existing.option_id
                )
                payload.update(
                    {
                        "results": results,
                        "total_votes": total_votes,
                        "selected_option_id": existing.option_id,
                    }
                )
            return JsonResponse(payload, status=409)
        messages.info(request, ALREADY_VOTED_MESSAGE)
        return redirect("polls:detail", pk=poll.pk)

    if wants_json:
        results, total_votes = _build_results(poll, selected_option_id=vote.option_id)
        response = JsonResponse(
            {
                "ok": True,
                "results": results,
                "total_votes": total_votes,
                "selected_option_id": vote.option_id,
            }
        )
    else:
        messages.success(request, "Oyun kaydedildi.")
        response = redirect("polls:detail", pk=poll.pk)

    if should_set_cookie:
        _set_voter_cookie(response, voter_token)

    return response


@login_required
@require_http_methods(["GET", "POST"])
def poll_create(request):
    if request.method == "POST":
        form = PollCreateForm(request.POST)
        if form.is_valid():
            poll = form.save(owner=request.user)
            messages.success(request, "Anketin yayınlandı.")
            return redirect("polls:detail", pk=poll.pk)
    else:
        form = PollCreateForm()

    return render(
        request,
        "polls/poll_form.html",
        {
            "form": form,
            "min_options": MIN_OPTIONS,
            "max_options": MAX_OPTIONS,
        },
    )


@login_required
@require_POST
def poll_delete(request, pk: int):
    poll = get_object_or_404(Poll, pk=pk)
    if poll.owner_id != request.user.pk:
        raise PermissionDenied("Yalnızca kendi anketini silebilirsin.")
    poll.delete()
    messages.info(request, "Anket silindi.")
    return redirect("polls:my_polls")


@login_required
@require_GET
def my_polls(request):
    queryset = (
        Poll.objects.filter(owner=request.user)
        .select_related("owner")
        .prefetch_related("options")
        .annotate(total_votes=Count("votes"))
        .order_by("-created_at", "-id")
    )
    paginator = Paginator(queryset, POLLS_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get("sayfa"))
    return render(request, "polls/my_polls.html", {"page_obj": page_obj})
