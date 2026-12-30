from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import MAX_OPTIONS, MIN_OPTIONS, PollCreateForm
from .models import Poll

POLLS_PER_PAGE = 10


@require_GET
def poll_list(request):
    queryset = Poll.objects.select_related("owner").prefetch_related("options")
    paginator = Paginator(queryset, POLLS_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get("sayfa"))
    return render(request, "polls/poll_list.html", {"page_obj": page_obj})


@require_GET
def poll_detail(request, pk: int):
    poll = get_object_or_404(
        Poll.objects.select_related("owner").prefetch_related("options"),
        pk=pk,
    )
    share_url = request.build_absolute_uri(request.path)
    return render(
        request,
        "polls/poll_detail.html",
        {
            "poll": poll,
            "share_url": share_url,
            "is_owner": request.user.is_authenticated and request.user.pk == poll.owner_id,
        },
    )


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
    )
    paginator = Paginator(queryset, POLLS_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get("sayfa"))
    return render(request, "polls/my_polls.html", {"page_obj": page_obj})
