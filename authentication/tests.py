from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse

User = get_user_model()


class AuthenticationFlowTests(TestCase):
    def test_registration_and_email_login(self):
        registration = self.client.post(
            reverse("register"),
            {
                "full_name": "Ada Lovelace",
                "username": "adalovelace",
                "email": "ada@example.com",
                "password": "Raven-lamp-92-harbor!",
                "confirm_password": "Raven-lamp-92-harbor!",
            },
        )
        self.assertRedirects(registration, reverse("login"))

        user = User.objects.get(username="adalovelace")
        self.assertEqual((user.first_name, user.last_name), ("Ada", "Lovelace"))

        response = self.client.post(
            reverse("login"),
            {
                "username": "ADA@example.com",
                "password": "Raven-lamp-92-harbor!",
                "remember_me": "on",
            },
        )
        self.assertRedirects(response, reverse("dashboard"))
        self.assertTrue(self.client.session.get_expire_at_browser_close() is False)

    def test_registration_rejects_mismatched_and_weak_passwords(self):
        response = self.client.post(
            reverse("register"),
            {
                "full_name": "Test User",
                "username": "testuser",
                "email": "test@example.com",
                "password": "123",
                "confirm_password": "456",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="testuser").exists())
        self.assertContains(response, "Passwords do not match")
        self.assertContains(response, "too short")

    def test_password_reset_sends_email_without_disclosing_account_existence(self):
        User.objects.create_user(
            username="resetuser",
            email="reset@example.com",
            password="Raven-lamp-92-harbor!",
        )
        with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
            response = self.client.post(
                reverse("password_reset"),
                {"email": "reset@example.com"},
            )
        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/authentication/reset/", mail.outbox[0].body)

    def test_availability_endpoint_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.get(reverse("register"))
        response = client.post(
            reverse("validate-username"),
            data='{"username":"newuser"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
