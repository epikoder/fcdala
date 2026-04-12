from django.urls import path
from . import views

# Public routes — no auth required
urlpatterns = [
    path("", views.welcome, name="welcome"),
    path("login/", views.login_view, name="login"),
    path("otp/", views.otp_verify, name="otp_verify"),
    path("logout/", views.logout_view, name="logout"),
]

# Authenticated user area — mounted at /app/
app_urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("onboarding/", views.onboarding_step1, name="onboarding_step1"),
    path("onboarding/step2/", views.onboarding_step2, name="onboarding_step2"),
    path("onboarding/step3/", views.onboarding_step3, name="onboarding_step3"),
    path("onboarding/step4/", views.onboarding_step4, name="onboarding_step4"),
]
