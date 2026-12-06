from django.urls import path

from .views import (
    EmailValidationView,
    LoginView,
    LogoutView,
    RegistrationView,
    TrulyPasswordResetCompleteView,
    TrulyPasswordResetConfirmView,
    TrulyPasswordResetDoneView,
    TrulyPasswordResetView,
    UsernameValidationView,
    change_password,
    profile,
)

urlpatterns = [
    path('register/', RegistrationView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('validate-username/', UsernameValidationView.as_view(), name='validate-username'),
    path('validate-email/', EmailValidationView.as_view(), name='validate-email'),
    path('password-reset/', TrulyPasswordResetView.as_view(), name='password_reset'),
    path('password-reset/done/', TrulyPasswordResetDoneView.as_view(), name='password_reset_done'),
    path(
        'reset/<uidb64>/<token>/',
        TrulyPasswordResetConfirmView.as_view(),
        name='password_reset_confirm',
    ),
    path('reset/done/', TrulyPasswordResetCompleteView.as_view(), name='password_reset_complete'),
    path('profile/', profile, name='profile'),
    path('password-change/', change_password, name='password_change'),
]