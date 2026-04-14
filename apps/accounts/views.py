from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django_hosts.resolvers import reverse_host

from .models import EnrollmentRecord, User, StaffRecord, normalize_phone
from .forms import (
    PhoneLoginForm,
    PfLoginForm,
    OTPForm,
    EnrollmentStep1Form,
    EnrollmentStep2Form,
    EnrollmentStep3Form,
    EnrollmentStep4Form,
)
from .otp import generate_otp, verify_otp
from .sms import send_otp_sms


# ── Routing helper ───────────────────────────────────────────────────────────

def _build_url(host_name, path, request):
    scheme = request.scheme
    host = reverse_host(host_name)
    port = request.get_port()
    default_port = "443" if scheme == "https" else "80"
    port_suffix = f":{port}" if port != default_port else ""
    return f"{scheme}://{host}{port_suffix}{path}"


def _post_login_redirect(user, request):
    if user.is_staff:
        return _build_url("admin", "/", request)
    if not user.profile_complete:
        return "/app/onboarding/"
    return "/app/"


# ── Public pages ─────────────────────────────────────────────────────────────

def welcome(request):
    return render(request, "accounts/welcome.html")


# ── OTP Login (step 1: PF number) ────────────────────────────────────────────

def login_view(request):
    if request.user.is_authenticated:
        return redirect(_post_login_redirect(request.user, request))
    if request.method == "POST":
        form = PfLoginForm(request.POST)
        if form.is_valid():
            pf_no = form.cleaned_data["pf_no"]
            try:
                user = User.objects.get(pf_no=pf_no, is_active=True)
            except User.DoesNotExist:
                form.add_error("pf_no", "No active account found for this PF number.")
            else:
                phone = user.phone
                token = generate_otp(phone)
                send_otp_sms(phone, token)
                request.session["otp_phone"] = phone
                # Mask phone for display: show last 4 digits
                masked = "***" + phone[-4:]
                return redirect("otp_verify")
    else:
        form = PfLoginForm()
    return render(request, "accounts/login.html", {"form": form})


# ── OTP Login (step 2: verify code) ──────────────────────────────────────────

def otp_verify(request):
    phone = request.session.get("otp_phone")
    if not phone:
        return redirect("login")

    masked = "***" + phone[-4:]

    if request.method == "POST":
        form = OTPForm(request.POST)
        if form.is_valid():
            token = form.cleaned_data["token"]
            if verify_otp(phone, token):
                try:
                    user = User.objects.get(phone=phone)
                except User.DoesNotExist:
                    messages.error(request, "Account not found.")
                    return redirect("login")
                del request.session["otp_phone"]
                login(request, user)
                return redirect(_post_login_redirect(user, request))
            else:
                form.add_error("token", "Invalid or expired code. Please try again.")
    else:
        form = OTPForm()
    return render(request, "accounts/otp_verify.html", {"form": form, "phone": phone, "masked": masked})


def logout_view(request):
    logout(request)
    return redirect("welcome")


# ── Authenticated user dashboard ──────────────────────────────────────────────

@login_required(login_url="/login/")
def dashboard(request):
    if request.user.is_staff:
        return redirect(_build_url("admin", "/", request))
    if not request.user.profile_complete:
        return redirect("/app/onboarding/")
    enrollment = getattr(request.user, "enrollment", None)
    staff_record = getattr(request.user, "staff_record", None)
    return render(request, "accounts/dashboard.html", {"enrollment": enrollment, "staff_record": staff_record})


# ── Onboarding wizard (for imported staff on first login) ────────────────────

def _require_incomplete_profile(request):
    """Returns (user, None) if ok, or (None, redirect) to abort."""
    if not request.user.is_authenticated:
        return None, redirect("/login/")
    if request.user.profile_complete:
        return None, redirect("/app/")
    return request.user, None


def _parse_staff_name(full_name):
    """Split 'ENGR. SAKA ABIODUN ISMAIL' → ('SAKA', 'ABIODUN', 'ISMAIL')."""
    parts = full_name.strip().split()
    # Drop leading title like "ENGR.", "ARC.", "MR.", etc.
    if parts and parts[0].endswith("."):
        parts = parts[1:]
    if not parts:
        return "", "", ""
    if len(parts) == 1:
        return parts[0].title(), "", ""
    if len(parts) == 2:
        return parts[0].title(), "", parts[1].title()
    return parts[0].title(), " ".join(parts[1:-1]).title(), parts[-1].title()


def _get_or_create_enrollment(user):
    try:
        return user.enrollment
    except EnrollmentRecord.DoesNotExist:
        pass
    staff = getattr(user, "staff_record", None)
    record = EnrollmentRecord(linked_user=user, phone=user.phone)
    if staff:
        record.pf_no = staff.pf_no
        record.cooperative = staff.cooperative
        record.cmn = staff.membership_no
        record.grade_level = staff.grade_level
        if staff.name:
            first, middle, last = _parse_staff_name(staff.name)
            record.first_name = first
            record.middle_name = middle
            record.last_name = last
    record.save()
    return record


@login_required(login_url="/login/")
def onboarding_step1(request):
    user, redir = _require_incomplete_profile(request)
    if redir:
        return redir
    enrollment = _get_or_create_enrollment(user)
    if request.method == "POST":
        form = EnrollmentStep1Form(request.POST, instance=enrollment)
        if form.is_valid():
            rec = form.save(commit=False)
            rec.step_completed = max(rec.step_completed, 1)
            rec.linked_user = user
            rec.save()
            return redirect("/app/onboarding/step2/")
    else:
        form = EnrollmentStep1Form(instance=enrollment)
    return render(request, "accounts/onboarding_step1.html", {"form": form, "enrollment": enrollment, "step": 1})


@login_required(login_url="/login/")
def onboarding_step2(request):
    user, redir = _require_incomplete_profile(request)
    if redir:
        return redir
    enrollment = _get_or_create_enrollment(user)
    if enrollment.step_completed < 1:
        return redirect("/app/onboarding/")
    if request.method == "POST":
        form = EnrollmentStep2Form(request.POST, instance=enrollment)
        if form.is_valid():
            rec = form.save(commit=False)
            rec.step_completed = max(rec.step_completed, 2)
            rec.save()
            return redirect("/app/onboarding/step3/")
    else:
        form = EnrollmentStep2Form(instance=enrollment)
    return render(request, "accounts/onboarding_step2.html", {"form": form, "enrollment": enrollment, "step": 2})


@login_required(login_url="/login/")
def onboarding_step3(request):
    user, redir = _require_incomplete_profile(request)
    if redir:
        return redir
    enrollment = _get_or_create_enrollment(user)
    if enrollment.step_completed < 2:
        return redirect("/app/onboarding/")
    if request.method == "POST":
        form = EnrollmentStep3Form(request.POST, instance=enrollment)
        if form.is_valid():
            rec = form.save(commit=False)
            rec.step_completed = max(rec.step_completed, 3)
            rec.save()
            return redirect("/app/onboarding/step4/")
    else:
        form = EnrollmentStep3Form(instance=enrollment)
    return render(request, "accounts/onboarding_step3.html", {"form": form, "enrollment": enrollment, "step": 3})


@login_required(login_url="/login/")
def onboarding_step4(request):
    user, redir = _require_incomplete_profile(request)
    if redir:
        return redir
    enrollment = _get_or_create_enrollment(user)
    if enrollment.step_completed < 3:
        return redirect("/app/onboarding/")
    if request.method == "POST":
        form = EnrollmentStep4Form(request.POST, request.FILES, instance=enrollment)
        if form.is_valid():
            rec = form.save(commit=False)
            rec.step_completed = 4
            rec.status = "approved"
            rec.save()
            user.profile_complete = True
            user.save(update_fields=["profile_complete"])
            messages.success(request, "Profile completed successfully. Welcome!")
            return redirect("/app/")
    else:
        form = EnrollmentStep4Form(instance=enrollment)
    return render(request, "accounts/onboarding_step4.html", {"form": form, "enrollment": enrollment, "step": 4})
