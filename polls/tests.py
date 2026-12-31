import uuid
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from .models import Option, Poll, Vote
from .views import ALREADY_VOTED_MESSAGE, VOTER_COOKIE_NAME

User = get_user_model()


class PollTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="sahip@example.com",
            username="anket_sahibi",
            password="StrongPassword!42",
        )
        self.other_user = User.objects.create_user(
            email="diger@example.com",
            username="diger_uye",
            password="StrongPassword!42",
        )
        self.list_url = reverse("polls:list")
        self.create_url = reverse("polls:create")
        self.my_polls_url = reverse("polls:my_polls")

    def _create_poll(self, owner=None, question="Bugün ne yapsam?", options=("Sinema", "Restoran")):
        poll = Poll.objects.create(owner=owner or self.owner, question=question)
        Option.objects.bulk_create(
            [Option(poll=poll, text=text, position=i) for i, text in enumerate(options, start=1)]
        )
        return poll

    def test_empty_state_message_shown(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Henüz anket yok. İlk kararsızlığını paylaş.")

    def test_guest_create_redirects_to_login_and_returns_to_form(self):
        response = self.client.get(self.create_url)
        expected_login = f"{reverse('accounts:login')}?next={self.create_url}"
        self.assertRedirects(response, expected_login)

        login_response = self.client.post(
            expected_login,
            {
                "email": "sahip@example.com",
                "password": "StrongPassword!42",
                "next": self.create_url,
            },
        )
        self.assertRedirects(login_response, self.create_url)

    def test_create_poll_with_2_and_5_options_succeeds(self):
        self.client.force_login(self.owner)

        res2 = self.client.post(
            self.create_url,
            {"question": "Kahve mi çay mı?", "options": ["Kahve", "Çay", "", "  ", ""]},
        )
        poll2 = Poll.objects.get(question="Kahve mi çay mı?")
        self.assertRedirects(res2, reverse("polls:detail", args=[poll2.pk]))
        self.assertEqual(
            list(poll2.options.values_list("position", "text")),
            [(1, "Kahve"), (2, "Çay")],
        )

        res5 = self.client.post(
            self.create_url,
            {
                "question": "Tatil için nereye gidelim?",
                "options": ["Antalya", "İzmir", "Muğla", "Kapadokya", "Karadeniz"],
            },
        )
        poll5 = Poll.objects.get(question="Tatil için nereye gidelim?")
        self.assertRedirects(res5, reverse("polls:detail", args=[poll5.pk]))
        self.assertEqual(poll5.options.count(), 5)

    def test_create_poll_rejects_1_and_6_options(self):
        self.client.force_login(self.owner)

        res1 = self.client.post(
            self.create_url,
            {"question": "Tek seçenekli soru?", "options": ["Sadece bir", "", "  "]},
        )
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(Poll.objects.count(), 0)
        self.assertContains(res1, "En az 2 seçenek eklemelisin.")

        res6 = self.client.post(
            self.create_url,
            {
                "question": "Altı seçenekli soru?",
                "options": ["1", "2", "3", "4", "5", "6"],
            },
        )
        self.assertEqual(res6.status_code, 200)
        self.assertEqual(Poll.objects.count(), 0)
        self.assertContains(res6, "En fazla 5 seçenek ekleyebilirsin.")

    def test_create_poll_rejects_duplicate_options_case_insensitive(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            self.create_url,
            {"question": "Hangisi daha iyi?", "options": ["Kahve", "kahve"]},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Poll.objects.count(), 0)
        self.assertContains(response, "Aynı seçeneği birden fazla kez yazamazsın.")

    def test_question_and_option_length_validation(self):
        self.client.force_login(self.owner)

        too_short = self.client.post(
            self.create_url,
            {"question": "Ne?", "options": ["A", "B"]},
        )
        self.assertEqual(too_short.status_code, 200)
        self.assertEqual(Poll.objects.count(), 0)

        too_long_q = self.client.post(
            self.create_url,
            {"question": "a" * 201, "options": ["A", "B"]},
        )
        self.assertEqual(too_long_q.status_code, 200)
        self.assertEqual(Poll.objects.count(), 0)

        too_long_opt = self.client.post(
            self.create_url,
            {"question": "Geçerli bir soru mu?", "options": ["x" * 81, "B"]},
        )
        self.assertEqual(too_long_opt.status_code, 200)
        self.assertEqual(Poll.objects.count(), 0)

    def test_list_ordered_newest_first_and_paginated_by_10(self):
        polls = [
            self._create_poll(question=f"Anket sorusu {i:02d}")
            for i in range(1, 13)
        ]

        page1 = self.client.get(self.list_url)
        self.assertEqual(page1.status_code, 200)
        self.assertEqual(len(page1.context["page_obj"].object_list), 10)
        self.assertEqual(page1.context["page_obj"].object_list[0].pk, polls[-1].pk)
        self.assertEqual(page1.context["page_obj"].object_list[-1].pk, polls[2].pk)

        page2 = self.client.get(f"{self.list_url}?sayfa=2")
        self.assertEqual(page2.status_code, 200)
        self.assertEqual(len(page2.context["page_obj"].object_list), 2)
        self.assertEqual(page2.context["page_obj"].object_list[0].pk, polls[1].pk)
        self.assertEqual(page2.context["page_obj"].object_list[1].pk, polls[0].pk)

    def test_list_has_no_n_plus_one_queries(self):
        for i in range(10):
            self._create_poll(question=f"Sorgu testi {i}")

        # 1 COUNT + 1 SELECT polls+owner + 1 prefetch options = 3 queries
        with self.assertNumQueries(3):
            response = self.client.get(self.list_url)
            self.assertEqual(response.status_code, 200)

    def test_delete_permissions_and_post_only(self):
        poll = self._create_poll()
        delete_url = reverse("polls:delete", args=[poll.pk])

        # Guest redirected to login
        guest_res = self.client.post(delete_url)
        self.assertRedirects(guest_res, f"{reverse('accounts:login')}?next={delete_url}")
        self.assertTrue(Poll.objects.filter(pk=poll.pk).exists())

        # Other user receives 403
        self.client.force_login(self.other_user)
        other_res = self.client.post(delete_url)
        self.assertEqual(other_res.status_code, 403)
        self.assertTrue(Poll.objects.filter(pk=poll.pk).exists())

        # Owner GET rejected with 405
        self.client.force_login(self.owner)
        get_res = self.client.get(delete_url)
        self.assertEqual(get_res.status_code, 405)
        self.assertTrue(Poll.objects.filter(pk=poll.pk).exists())

        # Owner POST deletes poll
        post_res = self.client.post(delete_url)
        self.assertRedirects(post_res, self.my_polls_url)
        self.assertFalse(Poll.objects.filter(pk=poll.pk).exists())

    def test_my_polls_shows_only_own_polls(self):
        own_poll = self._create_poll(owner=self.owner, question="Benim anketim")
        self._create_poll(owner=self.other_user, question="Başkasının anketi")

        self.client.force_login(self.owner)
        response = self.client.get(self.my_polls_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, own_poll.question)
        self.assertNotContains(response, "Başkasının anketi")

    def test_pages_show_username_and_never_expose_email(self):
        poll = self._create_poll()
        self.client.force_login(self.owner)

        for url in [self.list_url, reverse("polls:detail", args=[poll.pk]), self.my_polls_url]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, self.owner.username)
                self.assertNotContains(response, self.owner.email)

    def test_option_position_constraints(self):
        poll = self._create_poll(options=("Bir", "İki"))
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Option.objects.create(poll=poll, text="Tekrar sıra", position=1)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Option.objects.create(poll=poll, text="Altıncı", position=6)


class VoteTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@example.com",
            username="anket_sahibi",
            password="StrongPassword!42",
        )
        self.member = User.objects.create_user(
            email="member@example.com",
            username="oy_veren",
            password="StrongPassword!42",
        )
        self.poll = Poll.objects.create(owner=self.owner, question="Sinema mı restoran mı?")
        self.opt1 = Option.objects.create(poll=self.poll, text="Sinema", position=1)
        self.opt2 = Option.objects.create(poll=self.poll, text="Restoran", position=2)

        self.other_poll = Poll.objects.create(owner=self.owner, question="Çay mı kahve mi?")
        self.other_opt = Option.objects.create(poll=self.other_poll, text="Çay", position=1)
        Option.objects.create(poll=self.other_poll, text="Kahve", position=2)

        self.detail_url = reverse("polls:detail", args=[self.poll.pk])
        self.vote_url = reverse("polls:vote", args=[self.poll.pk])
        self.json_headers = {"HTTP_ACCEPT": "application/json"}

    def test_guest_vote_via_fetch_returns_results_and_sets_signed_cookie(self):
        response = self.client.post(
            self.vote_url,
            {"option": self.opt1.pk},
            **self.json_headers,
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["total_votes"], 1)
        self.assertEqual(data["selected_option_id"], self.opt1.pk)
        self.assertEqual(data["results"][0]["votes"], 1)
        self.assertEqual(data["results"][0]["percent"], 100)
        self.assertTrue(data["results"][0]["is_selected"])
        self.assertEqual(data["results"][1]["votes"], 0)
        self.assertNotIn(self.owner.email, response.content.decode())

        cookie = response.cookies[VOTER_COOKIE_NAME]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertEqual(Vote.objects.count(), 1)
        self.assertIsNone(Vote.objects.get().user)

    def test_guest_vote_without_js_redirects_to_results(self):
        response = self.client.post(self.vote_url, {"option": self.opt2.pk})
        self.assertRedirects(response, self.detail_url)
        self.assertIn(VOTER_COOKIE_NAME, response.cookies)

        detail_res = self.client.get(self.detail_url)
        self.assertContains(detail_res, "%100 (1 oy)")
        self.assertContains(detail_res, "Toplam 1 oy")
        self.assertNotContains(detail_res, 'id="vote-form"')

    def test_same_browser_second_vote_rejected(self):
        first = self.client.post(
            self.vote_url,
            {"option": self.opt1.pk},
            **self.json_headers,
        )
        self.assertEqual(first.status_code, 200)

        second = self.client.post(
            self.vote_url,
            {"option": self.opt2.pk},
            **self.json_headers,
        )
        self.assertEqual(second.status_code, 409)
        self.assertEqual(second.json()["error"], ALREADY_VOTED_MESSAGE)
        self.assertEqual(Vote.objects.count(), 1)
        self.assertEqual(Vote.objects.get().option_id, self.opt1.pk)

    def test_member_cannot_vote_twice_from_different_browser(self):
        browser_a = Client()
        browser_a.force_login(self.member)
        first = browser_a.post(
            self.vote_url,
            {"option": self.opt1.pk},
            **self.json_headers,
        )
        self.assertEqual(first.status_code, 200)

        browser_b = Client()
        browser_b.force_login(self.member)
        detail_b = browser_b.get(self.detail_url)
        self.assertContains(detail_b, "%100 (1 oy)")
        self.assertNotContains(detail_b, 'id="vote-form"')

        second = browser_b.post(
            self.vote_url,
            {"option": self.opt2.pk},
            **self.json_headers,
        )
        self.assertEqual(second.status_code, 409)
        self.assertEqual(second.json()["error"], ALREADY_VOTED_MESSAGE)
        self.assertEqual(Vote.objects.count(), 1)

    def test_guest_vote_then_login_on_same_browser_blocks_second_vote(self):
        first = self.client.post(
            self.vote_url,
            {"option": self.opt1.pk},
            **self.json_headers,
        )
        self.assertEqual(first.status_code, 200)

        self.client.force_login(self.member)
        second = self.client.post(
            self.vote_url,
            {"option": self.opt2.pk},
            **self.json_headers,
        )
        self.assertEqual(second.status_code, 409)
        self.assertEqual(second.json()["error"], ALREADY_VOTED_MESSAGE)
        self.assertEqual(Vote.objects.count(), 1)

    def test_owner_sees_results_before_voting_and_can_vote_once(self):
        Vote.objects.create(
            poll=self.poll,
            option=self.opt2,
            voter_token=uuid.uuid4(),
        )
        self.client.force_login(self.owner)

        before = self.client.get(self.detail_url)
        self.assertContains(before, "%100 (1 oy)")
        self.assertContains(before, 'id="vote-form"')

        vote_res = self.client.post(
            self.vote_url,
            {"option": self.opt1.pk},
            **self.json_headers,
        )
        self.assertEqual(vote_res.status_code, 200)
        self.assertEqual(vote_res.json()["total_votes"], 2)

        again = self.client.post(
            self.vote_url,
            {"option": self.opt2.pk},
            **self.json_headers,
        )
        self.assertEqual(again.status_code, 409)
        self.assertEqual(Vote.objects.count(), 2)

    def test_cannot_vote_with_option_from_another_poll(self):
        response = self.client.post(
            self.vote_url,
            {"option": self.other_opt.pk},
            **self.json_headers,
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Vote.objects.count(), 0)

    def test_invalid_option_and_get_request_rejected(self):
        self.assertEqual(self.client.get(self.vote_url).status_code, 405)

        bad_opt = self.client.post(
            self.vote_url,
            {"option": "not-an-id"},
            **self.json_headers,
        )
        self.assertEqual(bad_opt.status_code, 400)
        self.assertEqual(Vote.objects.count(), 0)

    def test_results_not_in_html_source_before_voting(self):
        for _ in range(3):
            Vote.objects.create(
                poll=self.poll,
                option=self.opt1,
                voter_token=uuid.uuid4(),
            )

        guest_client = Client()
        response = guest_client.get(self.detail_url)
        html = response.content.decode()
        self.assertNotIn("%100", html)
        self.assertNotIn("3 oy", html)
        self.assertNotIn("Toplam 3 oy", html)
        self.assertNotIn("result-list", html)
        self.assertIn('id="vote-form"', html)

    def test_tampered_cookie_ignored_safely(self):
        self.client.cookies[VOTER_COOKIE_NAME] = "tampered-value:bad-sig"
        detail = self.client.get(self.detail_url)
        self.assertEqual(detail.status_code, 200)
        vote_res = self.client.post(
            self.vote_url,
            {"option": self.opt1.pk},
            **self.json_headers,
        )
        self.assertEqual(vote_res.status_code, 200)
        self.assertEqual(Vote.objects.count(), 1)

    def test_integrity_error_returns_already_voted_message(self):
        with patch("polls.views.Vote.objects.create", side_effect=IntegrityError("dup")):
            response = self.client.post(
                self.vote_url,
                {"option": self.opt1.pk},
                **self.json_headers,
            )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"], ALREADY_VOTED_MESSAGE)

    def test_vote_db_constraints(self):
        token = uuid.uuid4()
        Vote.objects.create(poll=self.poll, option=self.opt1, user=self.member, voter_token=token)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Vote.objects.create(poll=self.poll, option=self.opt2, voter_token=token)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Vote.objects.create(
                    poll=self.poll,
                    option=self.opt2,
                    user=self.member,
                    voter_token=uuid.uuid4(),
                )

        # Multiple guest votes with different tokens are allowed
        Vote.objects.create(poll=self.poll, option=self.opt2, user=None, voter_token=uuid.uuid4())
        Vote.objects.create(poll=self.poll, option=self.opt2, user=None, voter_token=uuid.uuid4())
        self.assertEqual(Vote.objects.filter(poll=self.poll).count(), 3)

    def test_list_page_shows_total_votes_without_option_breakdown(self):
        Vote.objects.create(poll=self.poll, option=self.opt1, voter_token=uuid.uuid4())
        Vote.objects.create(poll=self.poll, option=self.opt1, voter_token=uuid.uuid4())
        response = self.client.get(reverse("polls:list"))
        self.assertContains(response, "2 oy")
        self.assertNotContains(response, "%100")
        self.assertNotContains(response, self.owner.email)


class AccessibilityTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="a11y@example.com",
            username="erisilebilir",
            password="StrongPassword!42",
        )
        self.create_url = reverse("polls:create")

    def _make_poll(self, question="Erişilebilirlik testi sorusu?"):
        poll = Poll.objects.create(owner=self.owner, question=question)
        Option.objects.create(poll=poll, text="Evet", position=1)
        Option.objects.create(poll=poll, text="Hayır", position=2)
        return poll

    def test_skip_link_and_main_landmark_on_every_page(self):
        poll = self._make_poll()
        urls = [
            reverse("polls:list"),
            reverse("polls:detail", args=[poll.pk]),
            reverse("accounts:login"),
            reverse("accounts:register"),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, 'href="#main-content"')
                self.assertContains(response, 'id="main-content"')
                self.assertContains(response, '<html lang="tr">')

    def test_question_error_is_linked_to_textarea(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            self.create_url,
            {"question": "Ne?", "options": ["A", "B"]},
        )
        self.assertContains(response, 'id="id_question-errors"')
        self.assertContains(response, 'aria-describedby="id_question-errors"')
        self.assertContains(response, 'aria-invalid="true"')

    def test_option_error_is_linked_to_option_inputs(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            self.create_url,
            {"question": "Geçerli bir soru mu?", "options": ["Tek", "", ""]},
        )
        self.assertContains(response, 'id="options-errors"')
        self.assertContains(response, 'aria-describedby="options-errors"')

    def test_valid_form_has_no_invalid_markers(self):
        self.client.force_login(self.owner)
        response = self.client.get(self.create_url)
        self.assertNotContains(response, "aria-invalid")

    def test_pagination_marks_current_page(self):
        for i in range(12):
            self._make_poll(question=f"Sayfalama sorusu {i:02d}?")
        response = self.client.get(reverse("polls:list"))
        self.assertContains(response, 'aria-current="page"')

    def test_results_region_is_labelled_and_focusable(self):
        poll = self._make_poll()
        self.client.force_login(self.owner)
        response = self.client.get(reverse("polls:detail", args=[poll.pk]))
        self.assertContains(response, 'aria-label="Sonuçlar"')
        self.assertContains(response, 'id="vote-status"')
        self.assertContains(response, 'id="vote-error"')

    def test_selected_result_has_text_alternative_to_checkmark(self):
        poll = self._make_poll()
        option = poll.options.first()
        client = Client()
        client.post(
            reverse("polls:vote", args=[poll.pk]),
            {"option": option.pk},
        )
        response = client.get(reverse("polls:detail", args=[poll.pk]))
        self.assertContains(response, "Senin seçimin: ")

    def test_custom_404_page_renders_in_turkish(self):
        with self.settings(DEBUG=False):
            response = self.client.get("/bu-sayfa-yok/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Sayfa bulunamadı", status_code=404)
        self.assertContains(response, "Ana sayfaya dön", status_code=404)
