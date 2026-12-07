"""Регистрация моделей трекера в административной панели."""

from django.contrib import admin

from .models import Category, Habit, HabitEntry


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "color", "habits_count", "created_at")
    list_filter = ("created_at",)
    search_fields = ("name", "user__username")
    ordering = ("name",)

    @admin.display(description="Привычек")
    def habits_count(self, obj):
        return obj.habits_count


@admin.register(Habit)
class HabitAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "user",
        "category",
        "target_type",
        "target_value",
        "unit",
        "is_archived",
        "created_at",
    )
    list_filter = ("target_type", "is_archived", "category", "created_at")
    search_fields = ("name", "description", "user__username")
    list_select_related = ("user", "category")
    autocomplete_fields = ("category",)


@admin.register(HabitEntry)
class HabitEntryAdmin(admin.ModelAdmin):
    list_display = ("habit", "date", "value", "is_done", "updated_at")
    list_filter = ("date", "habit__category")
    search_fields = ("habit__name", "note")
    list_select_related = ("habit",)
    date_hierarchy = "date"

    @admin.display(boolean=True, description="Выполнено")
    def is_done(self, obj):
        return obj.is_done
