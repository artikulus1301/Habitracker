"""Тесты аутентификации приложения accounts."""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


class AuthTests(TestCase):
    def test_register_creates_user_and_logs_in(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "newuser",
                "email": "new@example.com",
                "password1": "strong-pass-123",
                "password2": "strong-pass-123",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username="newuser").exists())
        # Пользователь сразу авторизован
        dashboard = self.client.get(reverse("tracker:dashboard"))
        self.assertEqual(dashboard.status_code, 200)

    def test_register_rejects_duplicate_email(self):
        User.objects.create_user("old", email="dup@example.com", password="pass12345")
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "another",
                "email": "dup@example.com",
                "password1": "strong-pass-123",
                "password2": "strong-pass-123",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context["form"], "email", "Пользователь с таким email уже зарегистрирован."
        )

    def test_login_existing_user(self):
        User.objects.create_user("vasya", password="pass12345")
        response = self.client.post(
            reverse("accounts:login"), {"username": "vasya", "password": "pass12345"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("tracker:dashboard"))

    def test_logout(self):
        User.objects.create_user("vasya", password="pass12345")
        self.client.login(username="vasya", password="pass12345")
        response = self.client.post(reverse("accounts:logout"))
        self.assertEqual(response.status_code, 302)

    def test_home_redirects_authenticated_user(self):
        User.objects.create_user("vasya", password="pass12345")
        self.client.login(username="vasya", password="pass12345")
        response = self.client.get(reverse("home"))
        self.assertRedirects(response, reverse("tracker:dashboard"))
