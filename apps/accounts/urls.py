from django.urls import path
from . import views

# Public routes — no auth required
urlpatterns = [
    path("", views.welcome, name="welcome"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("enroll/", views.enrollment_step1, name="enrollment_step1"),
    path("enroll/step2/", views.enrollment_step2, name="enrollment_step2"),
    path("enroll/step3/", views.enrollment_step3, name="enrollment_step3"),
    path("enroll/step4/", views.enrollment_step4, name="enrollment_step4"),
    path("enroll/complete/", views.awaiting_approval, name="awaiting_approval"),
]

# Authenticated user area — mounted at /app/
app_urlpatterns = [
    path("", views.dashboard, name="dashboard"),
]
