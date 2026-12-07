"""Модели трекера привычек: категории, привычки и ежедневные отметки."""

from datetime import timedelta

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Category(models.Model):
    """Категория, по которой группируются привычки пользователя."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="categories",
        verbose_name="Пользователь",
    )
    name = models.CharField("Название", max_length=100)
    color = models.CharField("Цвет", max_length=7, default="#4f46e5")
    created_at = models.DateTimeField("Создана", auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Категория"
        verbose_name_plural = "Категории"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "name"], name="unique_category_name_per_user"
            )
        ]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("tracker:category_list")

    @property
    def habits_count(self):
        return self.habits.count()


class Habit(models.Model):
    """Привычка (ежедневное действие), которую отслеживает пользователь."""

    class TargetType(models.TextChoices):
        BOOLEAN = "boolean", "Отметка (сделано / нет)"
        NUMERIC = "numeric", "Измеримая цель"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="habits",
        verbose_name="Пользователь",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="habits",
        verbose_name="Категория",
    )
    name = models.CharField("Название", max_length=120)
    description = models.TextField("Описание", blank=True)
    target_type = models.CharField(
        "Тип цели",
        max_length=10,
        choices=TargetType.choices,
        default=TargetType.BOOLEAN,
    )
    target_value = models.PositiveIntegerField("Цель за день", default=1)
    unit = models.CharField("Единица измерения", max_length=20, default="раз")
    color = models.CharField("Цвет", max_length=7, default="#4f46e5")
    is_archived = models.BooleanField("В архиве", default=False)
    created_at = models.DateTimeField("Создана", auto_now_add=True)

    class Meta:
        ordering = ["is_archived", "name"]
        verbose_name = "Привычка"
        verbose_name_plural = "Привычки"
        indexes = [
            models.Index(fields=["user", "is_archived"]),
        ]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("tracker:habit_detail", args=[self.pk])

    def is_done_value(self, value):
        """Определяет, выполнена ли привычка при заданном значении за день."""
        if self.target_type == self.TargetType.BOOLEAN:
            return value >= 1
        return value >= self.target_value

    def done_dates(self):
        """Множество дат, в которые привычка была выполнена."""
        return {entry.date for entry in self.entries.all() if entry.is_done}

    def current_streak(self, today=None):
        """Текущая серия: сколько дней подряд привычка выполняется по сегодня."""
        today = today or timezone.localdate()
        done = self.done_dates()
        if not done:
            return 0

        day = today
        if day not in done:
            # Серия не прерывается, если сегодня ещё не отмечено, но вчера —
            # отмечено. Начинаем отсчёт со вчерашнего дня.
            day = day - timedelta(days=1)
            if day not in done:
                return 0

        streak = 0
        while day in done:
            streak += 1
            day -= timedelta(days=1)
        return streak

    def longest_streak(self):
        """Самая длинная серия выполнения за всю историю."""
        done = sorted(self.done_dates())
        if not done:
            return 0

        best = current = 1
        for previous, nxt in zip(done, done[1:]):
            if (nxt - previous).days == 1:
                current += 1
                best = max(best, current)
            else:
                current = 1
        return best

    def completion_rate(self, days=30, today=None):
        """Доля выполненных дней за последние ``days`` дней (0..100)."""
        today = today or timezone.localdate()
        start = today - timedelta(days=days - 1)
        done = {date for date in self.done_dates() if start <= date <= today}
        return round(len(done) / days * 100)

    def entries_between(self, start, end):
        return self.entries.filter(date__range=(start, end)).order_by("date")


class HabitEntry(models.Model):
    """Отметка о выполнении привычки за конкретный день."""

    habit = models.ForeignKey(
        Habit,
        on_delete=models.CASCADE,
        related_name="entries",
        verbose_name="Привычка",
    )
    date = models.DateField("Дата", default=timezone.localdate)
    value = models.PositiveIntegerField("Значение", default=1)
    note = models.CharField("Заметка", max_length=255, blank=True)
    created_at = models.DateTimeField("Создана", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлена", auto_now=True)

    class Meta:
        ordering = ["-date"]
        verbose_name = "Отметка"
        verbose_name_plural = "Отметки"
        constraints = [
            models.UniqueConstraint(
                fields=["habit", "date"], name="unique_entry_per_habit_day"
            )
        ]
        indexes = [
            models.Index(fields=["date"]),
        ]

    def __str__(self):
        return f"{self.habit.name} — {self.date:%d.%m.%Y}"

    @property
    def is_done(self):
        return self.habit.is_done_value(self.value)
