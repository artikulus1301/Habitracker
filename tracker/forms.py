"""Формы трекера привычек."""

from django import forms
from django.utils import timezone

from habitracker.mixins import BootstrapFormMixin

from .models import Category, Habit, HabitEntry


class CategoryForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "color"]
        widgets = {
            "color": forms.TextInput(attrs={"type": "color"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if self.user is not None:
            duplicates = Category.objects.filter(user=self.user, name__iexact=name)
            if self.instance.pk:
                duplicates = duplicates.exclude(pk=self.instance.pk)
            if duplicates.exists():
                raise forms.ValidationError(
                    "Категория с таким названием уже существует."
                )
        return name


class HabitForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Habit
        fields = [
            "name",
            "description",
            "category",
            "target_type",
            "target_value",
            "unit",
            "color",
            "is_archived",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "color": forms.TextInput(attrs={"type": "color"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["category"].queryset = Category.objects.filter(user=user)
        self.fields["target_value"].min_value = 1

    def clean(self):
        cleaned = super().clean()
        target_type = cleaned.get("target_type")
        target_value = cleaned.get("target_value")
        if target_type == Habit.TargetType.BOOLEAN:
            cleaned["target_value"] = 1
        elif target_value is None:
            self.add_error("target_value", "Укажите цель за день.")
        return cleaned


class HabitEntryForm(BootstrapFormMixin, forms.ModelForm):
    """Форма ежедневной отметки для одной привычки."""

    class Meta:
        model = HabitEntry
        fields = ["date", "value", "note"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, habit=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.habit = habit
        if habit is not None:
            if habit.target_type == Habit.TargetType.BOOLEAN:
                self.fields["value"].widget = forms.HiddenInput()
                self.fields["value"].initial = 1
            self.fields["value"].label = f"Значение ({habit.unit})"

    def clean_date(self):
        date = self.cleaned_data["date"]
        if date > timezone.localdate():
            raise forms.ValidationError("Нельзя отмечать привычку в будущем.")
        return date

    def clean_value(self):
        value = self.cleaned_data.get("value")
        if self.habit and self.habit.target_type == Habit.TargetType.BOOLEAN:
            return 1
        if value is None:
            return 1
        return value
