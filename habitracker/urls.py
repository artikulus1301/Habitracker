"""Корневые маршруты проекта Habitracker."""

from django.contrib import admin
from django.urls import include, path

from tracker import views as tracker_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", tracker_views.home, name="home"),
    path("accounts/", include("accounts.urls")),
    path("", include("tracker.urls")),
]
