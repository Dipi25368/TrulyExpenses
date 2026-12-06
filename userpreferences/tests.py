from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import UserPreferences

User = get_user_model()


class UserPreferencesTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="prefsuser", password="Safe-pass-172!")

    def test_preferences_require_authentication(self):
        response = self.client.get(reverse("preferences"))
        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('preferences')}",
        )

    def test_currency_code_is_saved_and_invalid_values_are_rejected(self):
        self.client.login(username="prefsuser", password="Safe-pass-172!")
        response = self.client.post(reverse("preferences"), {"currency": "INR"})
        self.assertRedirects(response, reverse("preferences"))
        self.assertEqual(UserPreferences.objects.get(user=self.user).currency, "INR")

        response = self.client.post(reverse("preferences"), {"currency": "not-a-currency"})
        self.assertRedirects(response, reverse("preferences"))
        self.assertEqual(UserPreferences.objects.get(user=self.user).currency, "INR")
