from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AccountsTests(TestCase):
    def setUp(self):
        self.register_url = reverse("accounts:register")
        self.login_url = reverse("accounts:login")
        self.logout_url = reverse("accounts:logout")
        self.home_url = reverse("home")

    def test_register_success_lowercases_email_and_username(self):
        response = self.client.post(
            self.register_url,
            {
                "username": "Deneme_User1",
                "email": "Ali.Veli@Example.COM",
                "password": "StrongPassword!42",
                "password_confirm": "StrongPassword!42",
            },
        )
        self.assertRedirects(response, self.home_url)

        user = User.objects.get()
        self.assertEqual(user.username, "deneme_user1")
        self.assertEqual(user.email, "ali.veli@example.com")
        self.assertTrue(user.check_password("StrongPassword!42"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_duplicate_email_case_insensitive_rejected(self):
        User.objects.create_user(
            email="ayse@example.com",
            username="ayse1",
            password="StrongPassword!42",
        )
        response = self.client.post(
            self.register_url,
            {
                "username": "ayse2",
                "email": "AYSE@Example.com",
                "password": "StrongPassword!42",
                "password_confirm": "StrongPassword!42",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 1)
        self.assertFormError(
            response.context["form"],
            "email",
            "Bu e-posta adresi zaten kayıtlı.",
        )

    def test_duplicate_username_case_insensitive_rejected(self):
        User.objects.create_user(
            email="ayse@example.com",
            username="ayse_can",
            password="StrongPassword!42",
        )
        response = self.client.post(
            self.register_url,
            {
                "username": "AYSE_CAN",
                "email": "baska@example.com",
                "password": "StrongPassword!42",
                "password_confirm": "StrongPassword!42",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 1)
        self.assertFormError(
            response.context["form"],
            "username",
            "Bu kullanıcı adı zaten kullanılıyor.",
        )

    def test_invalid_username_rejected(self):
        for bad_username in ["ab", "a" * 21, "kullanıcı", "ad soyad", "ad-soyad"]:
            with self.subTest(username=bad_username):
                response = self.client.post(
                    self.register_url,
                    {
                        "username": bad_username,
                        "email": "yeni@example.com",
                        "password": "StrongPassword!42",
                        "password_confirm": "StrongPassword!42",
                    },
                )
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors.get("username"))

    def test_short_password_and_mismatch_rejected(self):
        short_response = self.client.post(
            self.register_url,
            {
                "username": "kisa_sifre",
                "email": "kisa@example.com",
                "password": "abc",
                "password_confirm": "abc",
            },
        )
        self.assertEqual(short_response.status_code, 200)
        self.assertTrue(short_response.context["form"].errors.get("password"))

        mismatch_response = self.client.post(
            self.register_url,
            {
                "username": "farkli_sifre",
                "email": "farkli@example.com",
                "password": "StrongPassword!42",
                "password_confirm": "OtherPassword!99",
            },
        )
        self.assertEqual(mismatch_response.status_code, 200)
        self.assertTrue(
            mismatch_response.context["form"].errors.get("password_confirm")
        )

    def test_login_with_email_case_insensitive_and_logout_post_only(self):
        user = User.objects.create_user(
            email="mehmet@example.com",
            username="mehmet_01",
            password="StrongPassword!42",
        )

        # Wrong password fails
        bad_login = self.client.post(
            self.login_url,
            {"email": "mehmet@example.com", "password": "wrongpassword"},
        )
        self.assertEqual(bad_login.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

        # Correct credentials succeed (even with uppercase email)
        good_login = self.client.post(
            self.login_url,
            {"email": "MEHMET@EXAMPLE.COM", "password": "StrongPassword!42"},
        )
        self.assertRedirects(good_login, self.home_url)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

        # GET logout is rejected
        get_logout = self.client.get(self.logout_url)
        self.assertEqual(get_logout.status_code, 405)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

        # POST logout works
        post_logout = self.client.post(self.logout_url)
        self.assertRedirects(post_logout, self.home_url)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_navbar_shows_username_and_never_exposes_email(self):
        user = User.objects.create_user(
            email="gizli.eposta@example.com",
            username="gorunen_ad",
            password="StrongPassword!42",
        )
        self.client.force_login(user)
        response = self.client.get(self.home_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "gorunen_ad")
        self.assertNotContains(response, "gizli.eposta@example.com")

    def test_login_next_redirect_ignores_external_url(self):
        User.objects.create_user(
            email="zeynep@example.com",
            username="zeynep_1",
            password="StrongPassword!42",
        )
        response = self.client.post(
            f"{self.login_url}?next=https://evil.example/phish",
            {
                "email": "zeynep@example.com",
                "password": "StrongPassword!42",
                "next": "https://evil.example/phish",
            },
        )
        self.assertRedirects(response, self.home_url)

    def test_db_enforces_unique_constraints(self):
        User.objects.create_user(
            email="tek@example.com",
            username="tek_user",
            password="StrongPassword!42",
        )
        with self.assertRaises(IntegrityError):
            User.objects.create(
                email="tek@example.com",
                username="baska_user",
            )


class AccountsAccessibilityTests(TestCase):
    def test_register_error_is_linked_to_field(self):
        User.objects.create_user(
            email="var@example.com",
            username="var_olan",
            password="StrongPassword!42",
        )
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "yeni_kisi",
                "email": "var@example.com",
                "password": "StrongPassword!42",
                "password_confirm": "StrongPassword!42",
            },
        )
        self.assertContains(response, 'id="id_email-errors"')
        self.assertContains(response, 'aria-describedby="id_email-errors"')
        self.assertContains(response, 'aria-invalid="true"')

    def test_login_page_without_errors_has_no_invalid_markers(self):
        response = self.client.get(reverse("accounts:login"))
        self.assertNotContains(response, "aria-invalid")
