from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import Option, Poll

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
