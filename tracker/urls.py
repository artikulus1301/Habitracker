"""Маршруты приложения tracker."""

from django.urls import path

from . import views

app_name = "tracker"

urlpatterns = [
    path("dashboard/", views.dashboard, name="dashboard"),
    # Привычки
    path("habits/", views.habit_list, name="habit_list"),
    path("habits/new/", views.habit_create, name="habit_create"),
    path("habits/<int:pk>/", views.habit_detail, name="habit_detail"),
    path("habits/<int:pk>/edit/", views.habit_edit, name="habit_edit"),
    path("habits/<int:pk>/delete/", views.habit_delete, name="habit_delete"),
    path("habits/<int:pk>/log/", views.log_entry, name="log_entry"),
    path("habits/<int:pk>/toggle/", views.toggle_entry, name="toggle_entry"),
    path("entries/<int:pk>/delete/", views.entry_delete, name="entry_delete"),
    # Категории
    path("categories/", views.category_list, name="category_list"),
    path("categories/new/", views.category_create, name="category_create"),
    path("categories/<int:pk>/edit/", views.category_edit, name="category_edit"),
    path("categories/<int:pk>/delete/", views.category_delete, name="category_delete"),
    # Журнал и статистика
    path("log/", views.log_list, name="log_list"),
    path("stats/", views.stats, name="stats"),
    path("export/", views.export_csv, name="export_csv"),
]
