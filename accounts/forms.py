"""Формы приложения accounts: регистрация и вход."""

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from habitracker.mixins import BootstrapFormMixin


class RegisterForm(BootstrapFormMixin, UserCreationForm):
    """Форма регистрации нового пользователя с обязательным email."""

    email = forms.EmailField(label="Email", required=True)

    class Meta:
        model = User
        fields = ["username", "email", "password1", "password2"]

    def clean_email(self):
        email = self.cleaned_data["email"]
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Пользователь с таким email уже зарегистрирован."
            )
        return email


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    """Форма входа (обёртка для единого оформления полей)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs["autofocus"] = True
