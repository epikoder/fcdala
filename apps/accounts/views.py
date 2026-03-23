import secrets
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.conf import settings

from .models import EnrollmentRecord, User
from .forms import (
    EnrollmentStep1Form,
    EnrollmentStep2Form,
    EnrollmentStep3Form,
    EnrollmentStep4Form,
)


def _post_login_redirect(user):
    """Return the correct redirect after login based on user role."""
    if user.is_staff:
        return "portal_dashboard"
    return "dashboard"


def welcome(request):
    if request.user.is_authenticated:
        return redirect(_post_login_redirect(request.user))
    return render(request, "accounts/welcome.html")


def login_view(request):
    if request.user.is_authenticated:
        return redirect(_post_login_redirect(request.user))
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=email, password=password)
        if user is None:
            messages.error(request, "Invalid email or password.")
        elif not user.is_active:
            messages.error(request, "Your account is not yet active. Please await admin approval.")
        else:
            login(request, user)
            return redirect(_post_login_redirect(user))
    return render(request, "accounts/login.html")


def logout_view(request):
    logout(request)
    return redirect("welcome")


def dashboard(request):
    if not request.user.is_authenticated:
        return redirect("login")
    if request.user.is_staff:
        return redirect("portal_dashboard")
    return render(request, "accounts/dashboard.html")


# ── Enrollment wizard ────────────────────────────────────────────────────────

def _get_enrollment(request):
    """Return the in-progress enrollment from the session, or None."""
    eid = request.session.get("enrollment_id")
    if eid:
        try:
            return EnrollmentRecord.objects.get(pk=eid)
        except EnrollmentRecord.DoesNotExist:
            del request.session["enrollment_id"]
    return None


def enrollment_step1(request):
    enrollment = _get_enrollment(request)
    if request.method == "POST":
        form = EnrollmentStep1Form(request.POST, instance=enrollment)
        if form.is_valid():
            record = form.save(commit=False)
            record.step_completed = max(record.step_completed, 1)
            record.save()
            request.session["enrollment_id"] = record.pk
            return redirect("enrollment_step2")
    else:
        form = EnrollmentStep1Form(instance=enrollment)
    return render(request, "accounts/enrollment_step1.html", {"form": form, "step": 1})


def enrollment_step2(request):
    enrollment = _get_enrollment(request)
    if not enrollment or enrollment.step_completed < 1:
        return redirect("enrollment_step1")
    if request.method == "POST":
        form = EnrollmentStep2Form(request.POST, instance=enrollment)
        if form.is_valid():
            record = form.save(commit=False)
            record.step_completed = max(record.step_completed, 2)
            record.save()
            return redirect("enrollment_step3")
    else:
        form = EnrollmentStep2Form(instance=enrollment)
    return render(request, "accounts/enrollment_step2.html", {"form": form, "step": 2, "enrollment": enrollment})


def enrollment_step3(request):
    enrollment = _get_enrollment(request)
    if not enrollment or enrollment.step_completed < 2:
        return redirect("enrollment_step1")
    if request.method == "POST":
        form = EnrollmentStep3Form(request.POST, instance=enrollment)
        if form.is_valid():
            record = form.save(commit=False)
            record.step_completed = max(record.step_completed, 3)
            record.save()
            return redirect("enrollment_step4")
    else:
        form = EnrollmentStep3Form(instance=enrollment)
    return render(request, "accounts/enrollment_step3.html", {"form": form, "step": 3, "enrollment": enrollment})


def enrollment_step4(request):
    enrollment = _get_enrollment(request)
    if not enrollment or enrollment.step_completed < 3:
        return redirect("enrollment_step1")
    if request.method == "POST":
        form = EnrollmentStep4Form(request.POST, request.FILES, instance=enrollment)
        if form.is_valid():
            record = form.save(commit=False)
            record.step_completed = 4
            record.status = "pending"
            record.save()
            del request.session["enrollment_id"]
            return redirect("awaiting_approval")
    else:
        form = EnrollmentStep4Form(instance=enrollment)
    return render(request, "accounts/enrollment_step4.html", {"form": form, "step": 4, "enrollment": enrollment})


def awaiting_approval(request):
    return render(request, "accounts/awaiting_approval.html")
