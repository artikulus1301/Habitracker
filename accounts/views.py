"""Представления аутентификации: регистрация, вход, выход."""

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render

from .forms import LoginForm, RegisterForm


class CustomLoginView(LoginView):
    """Вход с кастомной формой (Bootstrap-оформление)."""

    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


def register(request):
    """Регистрация нового пользователя с автоматическим входом."""
    if request.user.is_authenticated:
        return redirect("tracker:dashboard")

    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Аккаунт создан. Добро пожаловать!")
        return redirect("tracker:dashboard")
    return render(request, "accounts/register.html", {"form": form})
