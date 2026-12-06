import json

from django.contrib import auth, messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.views import (
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.utils.decorators import method_decorator

from .forms import ProfileForm, RegistrationForm

User = get_user_model()


def _json_payload(request):
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


class EmailValidationView(View):
    def post(self, request):
        data = _json_payload(request)
        email = data.get("email") if data else None
        if not isinstance(email, str):
            return JsonResponse({"email_error": "Enter a valid email address."}, status=400)

        email = email.strip()
        try:
            validate_email(email)
        except ValidationError:
            return JsonResponse({"email_error": "Enter a valid email address."}, status=400)

        if User.objects.filter(email__iexact=email).exists():
            return JsonResponse({"email_error": "Email already exists."}, status=409)

        return JsonResponse({"email_valid": True})


class UsernameValidationView(View):
    def post(self, request):
        data = _json_payload(request)
        username = data.get("username") if data else None
        if not isinstance(username, str) or not username.strip().isalnum():
            return JsonResponse(
                {"username_error": "Username should only contain alphanumeric characters."},
                status=400,
            )

        if User.objects.filter(username__iexact=username.strip()).exists():
            return JsonResponse({"username_error": "Username already exists."}, status=409)

        return JsonResponse({"username_valid": True})


class RegistrationView(View):
    def get(self, request):
        return render(request, "authentication/register.html", {"form": RegistrationForm()})

    def post(self, request):
        form = RegistrationForm(request.POST)
        if not form.is_valid():
            return render(request, "authentication/register.html", {"form": form})

        form.save()
        messages.success(request, "Account successfully created. You can now sign in.")
        return redirect("login")


class LoginView(View):
    def get(self, request):
        if request.user.is_authenticated:
            return redirect("dashboard")
        return render(request, "authentication/login.html")

    def post(self, request):
        identifier = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        username = identifier
        if "@" in identifier:
            matched_user = User.objects.filter(email__iexact=identifier).first()
            username = matched_user.username if matched_user else ""

        user = auth.authenticate(request, username=username, password=password)
        if user is None:
            messages.error(request, "Invalid credentials, please try again.")
            return render(request, "authentication/login.html", status=400)

        auth.login(request, user)
        if request.POST.get("remember_me"):
            request.session.set_expiry(60 * 60 * 24 * 14)
        else:
            request.session.set_expiry(0)

        messages.success(request, f"Welcome, {user.username}! You are now logged in.")
        next_url = request.POST.get("next") or request.GET.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(next_url)
        return redirect("dashboard")


@method_decorator(login_required, name="dispatch")
class LogoutView(View):
    def post(self, request):
        auth.logout(request)
        messages.success(request, "You have been logged out.")
        return redirect("login")


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile updated.")
        return redirect("profile")
    return render(request, "authentication/profile.html", {"form": form})


@login_required
def change_password(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "Password changed.")
        return redirect("profile")
    return render(request, "authentication/change_password.html", {"form": form})


class TrulyPasswordResetView(PasswordResetView):
    template_name = "authentication/reset-password.html"
    email_template_name = "authentication/password_reset_email.html"
    subject_template_name = "authentication/password_reset_subject.txt"
    success_url = reverse_lazy("password_reset_done")


class TrulyPasswordResetDoneView(PasswordResetDoneView):
    template_name = "authentication/password_reset_done.html"


class TrulyPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = "authentication/set-newpassword.html"
    success_url = reverse_lazy("password_reset_complete")


class TrulyPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = "authentication/password_reset_complete.html"
