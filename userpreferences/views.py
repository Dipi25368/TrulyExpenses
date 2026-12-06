import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .models import UserPreferences


@login_required(login_url="login")
def index(request):
    file_path = settings.BASE_DIR / "currencies.json"
    with file_path.open(encoding="utf-8") as json_file:
        currency_names = json.load(json_file)

    user_preferences = UserPreferences.objects.filter(user=request.user).first()
    if request.method == "POST":
        currency = request.POST.get("currency", "")
        if currency not in currency_names:
            messages.error(request, "Choose a supported currency.")
            return redirect("preferences")

        user_preferences, _ = UserPreferences.objects.get_or_create(user=request.user)
        user_preferences.currency = currency
        user_preferences.save(update_fields=["currency"])
        messages.success(request, "Changes saved.")
        return redirect("preferences")

    selected_currency = user_preferences.currency if user_preferences else ""
    if selected_currency not in currency_names:
        selected_currency = next(
            (
                code
                for code, name in currency_names.items()
                if name == selected_currency
            ),
            "",
        )

    currencies = [
        {"code": code, "name": name}
        for code, name in currency_names.items()
    ]
    return render(
        request,
        "preferences/index.html",
        {
            "currencies": currencies,
            "user_preferences": user_preferences,
            "selected_currency": selected_currency,
        },
    )
