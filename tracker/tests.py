"""Тесты моделей и представлений трекера привычек."""

from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Category, Habit, HabitEntry


class HabitModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ivan", password="pass12345")
        self.habit = Habit.objects.create(
            user=self.user,
            name="Зарядка",
            target_type=Habit.TargetType.BOOLEAN,
        )

    def test_boolean_habit_done_logic(self):
        self.assertTrue(self.habit.is_done_value(1))
        self.assertFalse(self.habit.is_done_value(0))

    def test_numeric_habit_target_logic(self):
        habit = Habit.objects.create(
            user=self.user,
            name="Вода",
            target_type=Habit.TargetType.NUMERIC,
            target_value=8,
            unit="стаканов",
        )
        self.assertTrue(habit.is_done_value(8))
        self.assertFalse(habit.is_done_value(7))

    def test_current_streak_counts_consecutive_days(self):
        today = timezone.localdate()
        for offset in range(3):
            HabitEntry.objects.create(habit=self.habit, date=today - timedelta(days=offset))
        self.assertEqual(self.habit.current_streak(today), 3)

    def test_current_streak_zero_when_gap(self):
        today = timezone.localdate()
        HabitEntry.objects.create(habit=self.habit, date=today)
        HabitEntry.objects.create(habit=self.habit, date=today - timedelta(days=3))
        self.assertEqual(self.habit.current_streak(today), 1)

    def test_longest_streak(self):
        today = timezone.localdate()
        for offset in [0, 1, 2, 5, 6]:
            HabitEntry.objects.create(habit=self.habit, date=today - timedelta(days=offset))
        self.assertEqual(self.habit.longest_streak(), 3)

    def test_completion_rate(self):
        today = timezone.localdate()
        for offset in range(5):
            HabitEntry.objects.create(habit=self.habit, date=today - timedelta(days=offset))
        # 5 выполненных дней из 10 -> 50%
        self.assertEqual(self.habit.completion_rate(10, today), 50)

    def test_entry_is_done_property(self):
        entry = HabitEntry.objects.create(habit=self.habit, value=1)
        self.assertTrue(entry.is_done)
        entry.value = 0
        self.assertFalse(entry.is_done)


class TrackerViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("petr", password="pass12345")
        self.other = User.objects.create_user("guest", password="pass12345")
        self.category = Category.objects.create(user=self.user, name="Здоровье")
        self.habit = Habit.objects.create(
            user=self.user, name="Бег", category=self.category
        )
        self.client.force_login(self.user)

    def test_dashboard_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("tracker:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_dashboard_renders(self):
        response = self.client.get(reverse("tracker:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Бег")

    def test_create_habit(self):
        response = self.client.post(
            reverse("tracker:habit_create"),
            {
                "name": "Медитация",
                "description": "",
                "category": self.category.pk,
                "target_type": Habit.TargetType.BOOLEAN,
                "target_value": 1,
                "unit": "раз",
                "color": "#4f46e5",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Habit.objects.filter(user=self.user, name="Медитация").exists()
        )

    def test_toggle_entry_creates_and_removes(self):
        url = reverse("tracker:toggle_entry", args=[self.habit.pk])
        self.client.post(url)
        self.assertEqual(self.habit.entries.count(), 1)
        self.client.post(url)
        self.assertEqual(self.habit.entries.count(), 0)

    def test_log_numeric_entry(self):
        habit = Habit.objects.create(
            user=self.user,
            name="Вода",
            target_type=Habit.TargetType.NUMERIC,
            target_value=8,
        )
        response = self.client.post(
            reverse("tracker:log_entry", args=[habit.pk]),
            {"date": timezone.localdate().isoformat(), "value": 5, "note": "утро"},
        )
        self.assertEqual(response.status_code, 302)
        entry = habit.entries.get()
        self.assertEqual(entry.value, 5)
        self.assertFalse(entry.is_done)

    def test_cannot_access_other_user_habit(self):
        other_habit = Habit.objects.create(user=self.other, name="Чужое")
        response = self.client.get(
            reverse("tracker:habit_detail", args=[other_habit.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_log_list_filters_by_category_and_status(self):
        HabitEntry.objects.create(habit=self.habit, value=1)
        other_category = Category.objects.create(user=self.user, name="Работа")
        other_habit = Habit.objects.create(
            user=self.user, name="Отчёт", category=other_category, target_value=1
        )
        HabitEntry.objects.create(habit=other_habit, value=1)

        response = self.client.get(
            reverse("tracker:log_list"), {"category": self.category.pk, "status": "done"}
        )
        entries = list(response.context["entries"])
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].habit, self.habit)

    def test_log_list_filters_by_date_range(self):
        today = timezone.localdate()
        HabitEntry.objects.create(habit=self.habit, date=today - timedelta(days=10), value=1)
        HabitEntry.objects.create(habit=self.habit, date=today, value=1)
        response = self.client.get(
            reverse("tracker:log_list"),
            {
                "date_from": (today - timedelta(days=1)).isoformat(),
                "date_to": today.isoformat(),
            },
        )
        self.assertEqual(len(response.context["entries"]), 1)

    def test_stats_page(self):
        HabitEntry.objects.create(habit=self.habit, value=1)
        response = self.client.get(reverse("tracker:stats"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["has_data"])

    def test_export_csv(self):
        HabitEntry.objects.create(habit=self.habit, value=1)
        response = self.client.get(reverse("tracker:export_csv"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("Бег", response.content.decode("utf-8"))

    def test_category_create_unique_per_user(self):
        response = self.client.post(
            reverse("tracker:category_create"), {"name": "Здоровье", "color": "#000000"}
        )
        # Дубликат названия у того же пользователя не создаётся
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Category.objects.filter(user=self.user, name="Здоровье").count(), 1)
