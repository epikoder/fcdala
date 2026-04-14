import io
import phonenumbers
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.db.models import Q
from django.core.mail import send_mail
from django.conf import settings
from django_hosts.resolvers import reverse_host

from apps.accounts.models import (
    EnrollmentRecord, User, StaffRecord,
    STATUS_PENDING, STATUS_APPROVED, STATUS_REJECTED, normalize_phone,
)
from apps.applications.models import LandApplication
from apps.lands.models import Land, LAND_STATUS_ALLOCATED, LAND_STATUS_AVAILABLE, LAND_USE_CHOICES
from apps.payments.models import CollectionRecord, RemittanceRecord
from apps.accounts.forms import StaffImportForm
from .models import PortalSettings


def _build_url(host_name, path, request):
    scheme = request.scheme
    host = reverse_host(host_name)
    port = request.get_port()
    default_port = "443" if scheme == "https" else "80"
    port_suffix = f":{port}" if port != default_port else ""
    return f"{scheme}://{host}{port_suffix}{path}"


def staff_required(view_func):
    from functools import wraps

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        login_url = _build_url("admin", "/login/", request)
        decorated = login_required(
            user_passes_test(lambda u: u.is_staff, login_url=login_url)(view_func),
            login_url=login_url,
        )
        return decorated(request, *args, **kwargs)

    return _wrapped


# ── Admin login / OTP / logout ───────────────────────────────────────────────

def admin_login_view(request):
    """Admin (executive) login: email + password, then OTP is sent to registered phone."""
    from apps.accounts.forms import AdminEmailLoginForm
    from apps.accounts.otp import generate_otp
    from apps.accounts.sms import send_otp_sms
    from django.contrib.auth.hashers import check_password

    if request.user.is_authenticated and request.user.is_staff:
        return redirect("portal_dashboard")

    if request.method == "POST":
        form = AdminEmailLoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"].lower().strip()
            password = form.cleaned_data["password"]
            # Authenticate: email + password
            try:
                user = User.objects.get(email__iexact=email, is_staff=True, is_active=True)
            except User.DoesNotExist:
                form.add_error("email", "No admin account found with this email address.")
                return render(request, "portal/admin_login.html", {"form": form})

            if not user.check_password(password):
                form.add_error("password", "Incorrect password.")
                return render(request, "portal/admin_login.html", {"form": form})

            # Credentials valid — send OTP to admin's registered phone
            if not user.phone:
                messages.error(request, "Your account has no registered phone number. Contact IT support.")
                return render(request, "portal/admin_login.html", {"form": form})

            token = generate_otp(user.phone)
            send_otp_sms(user.phone, token)
            request.session["otp_phone"] = user.phone
            request.session["otp_admin"] = True
            masked = "***" + user.phone[-4:]
            return redirect("admin_otp_verify")
    else:
        form = AdminEmailLoginForm()
    return render(request, "portal/admin_login.html", {"form": form})


def admin_otp_verify(request):
    from django.contrib.auth import login
    from apps.accounts.forms import OTPForm
    from apps.accounts.otp import verify_otp

    phone = request.session.get("otp_phone")
    if not phone or not request.session.get("otp_admin"):
        return redirect("admin_login")

    masked = "***" + phone[-4:]

    if request.method == "POST":
        form = OTPForm(request.POST)
        if form.is_valid():
            token = form.cleaned_data["token"]
            if verify_otp(phone, token):
                try:
                    user = User.objects.get(phone=phone, is_staff=True)
                except User.DoesNotExist:
                    messages.error(request, "Admin account not found.")
                    return redirect("admin_login")
                del request.session["otp_phone"]
                del request.session["otp_admin"]
                login(request, user)
                return redirect("portal_dashboard")
            else:
                form.add_error("token", "Invalid or expired code. Please try again.")
    else:
        form = OTPForm()
    return render(request, "portal/admin_otp_verify.html", {"form": form, "phone": phone, "masked": masked})


def admin_logout_view(request):
    from django.contrib.auth import logout
    logout(request)
    return redirect("admin_login")


# ── Dashboard ─────────────────────────────────────────────────────────────────

@staff_required
def dashboard(request):
    stats = {
        "total_enrollments": EnrollmentRecord.objects.count(),
        "pending_enrollments": EnrollmentRecord.objects.filter(status=STATUS_PENDING).count(),
        "approved_enrollments": EnrollmentRecord.objects.filter(status=STATUS_APPROVED).count(),
        "total_applications": LandApplication.objects.count(),
        "pending_applications": LandApplication.objects.filter(status="pending").count(),
        "total_collections": CollectionRecord.objects.count(),
        "total_remittances": RemittanceRecord.objects.count(),
        "total_staff": StaffRecord.objects.count(),
    }
    recent_enrollments = EnrollmentRecord.objects.filter(is_archived=False).order_by("-created_at")[:5]
    return render(request, "portal/dashboard.html", {"stats": stats, "recent_enrollments": recent_enrollments})


# ── Enrollment ────────────────────────────────────────────────────────────────

@staff_required
def enrollment_list(request):
    show_archived = request.GET.get("archived") == "1"
    qs = EnrollmentRecord.objects.filter(is_archived=show_archived)

    status_filter = request.GET.get("status", "")
    cooperative_filter = request.GET.get("cooperative", "")
    search = request.GET.get("q", "").strip()

    if status_filter:
        qs = qs.filter(status=status_filter)
    if cooperative_filter:
        qs = qs.filter(cooperative=cooperative_filter)
    if search:
        qs = qs.filter(
            Q(first_name__icontains=search) | Q(last_name__icontains=search) |
            Q(phone__icontains=search) | Q(pf_no__icontains=search)
        )

    return render(request, "portal/enrollment_list.html", {
        "enrollments": qs,
        "status_filter": status_filter,
        "cooperative_filter": cooperative_filter,
        "search": search,
        "show_archived": show_archived,
        "cooperative_choices": settings.PROJECT_CONFIG["COOPERATIVE_CHOICES"],
    })


@staff_required
def enrollment_detail(request, pk):
    enrollment = get_object_or_404(EnrollmentRecord, pk=pk)
    return render(request, "portal/enrollment_detail.html", {"enrollment": enrollment})


@staff_required
def approve_enrollment(request, pk):
    enrollment = get_object_or_404(EnrollmentRecord, pk=pk)
    if enrollment.status != STATUS_PENDING:
        messages.warning(request, "This enrollment has already been processed.")
        return redirect("portal_enrollment_detail", pk=pk)
    if request.method == "POST":
        # Create user if not exists
        user, created = User.objects.get_or_create(
            phone=normalize_phone(enrollment.phone),
            defaults={"is_active": True, "pf_no": enrollment.pf_no or None},
        )
        if created:
            user.set_unusable_password()
            user.save()
        enrollment.status = STATUS_APPROVED
        enrollment.linked_user = user
        enrollment.rejection_reason = ""
        enrollment.save()
        messages.success(request, f"Enrollment approved for {enrollment.full_name}.")
        return redirect("portal_enrollment_detail", pk=pk)
    return render(request, "portal/enrollment_approve_confirm.html", {"enrollment": enrollment})


@staff_required
def reject_enrollment(request, pk):
    enrollment = get_object_or_404(EnrollmentRecord, pk=pk)
    if enrollment.status != STATUS_PENDING:
        messages.warning(request, "This enrollment has already been processed.")
        return redirect("portal_enrollment_detail", pk=pk)
    if request.method == "POST":
        reason = request.POST.get("reason", "").strip()
        enrollment.status = STATUS_REJECTED
        enrollment.rejection_reason = reason
        enrollment.save()
        messages.error(request, "Enrollment rejected.")
        return redirect("portal_enrollment_detail", pk=pk)
    return render(request, "portal/enrollment_reject_confirm.html", {"enrollment": enrollment})


@staff_required
def archive_enrollment(request, pk):
    enrollment = get_object_or_404(EnrollmentRecord, pk=pk)
    if request.method == "POST":
        enrollment.is_archived = not enrollment.is_archived
        enrollment.save(update_fields=["is_archived"])
        action = "archived" if enrollment.is_archived else "restored"
        messages.success(request, f"Enrollment {action}.")
    return redirect("portal_enrollment_list")


# ── Applications ──────────────────────────────────────────────────────────────

@staff_required
def applications_list(request):
    show_archived = request.GET.get("archived") == "1"
    qs = LandApplication.objects.filter(is_archived=show_archived).select_related("enrollment")

    status_filter = request.GET.get("status", "")
    search = request.GET.get("q", "").strip()
    if status_filter:
        qs = qs.filter(status=status_filter)
    if search:
        qs = qs.filter(
            Q(application_ref__icontains=search) |
            Q(enrollment__first_name__icontains=search) |
            Q(enrollment__last_name__icontains=search)
        )
    return render(request, "portal/applications_list.html", {
        "applications": qs,
        "status_filter": status_filter,
        "search": search,
        "show_archived": show_archived,
    })


@staff_required
def application_detail(request, pk):
    application = get_object_or_404(LandApplication.objects.select_related("enrollment"), pk=pk)
    return render(request, "portal/application_detail.html", {"application": application})


@staff_required
def archive_application(request, pk):
    app = get_object_or_404(LandApplication, pk=pk)
    if request.method == "POST":
        app.is_archived = not app.is_archived
        app.save(update_fields=["is_archived"])
        action = "archived" if app.is_archived else "restored"
        messages.success(request, f"Application {action}.")
    return redirect("portal_applications_list")


# ── Collections ───────────────────────────────────────────────────────────────

@staff_required
def collections_list(request):
    show_archived = request.GET.get("archived") == "1"
    qs = CollectionRecord.objects.filter(is_archived=show_archived).select_related("application__enrollment")
    search = request.GET.get("q", "").strip()
    if search:
        qs = qs.filter(
            Q(receipt_no__icontains=search) |
            Q(application__enrollment__last_name__icontains=search)
        )
    return render(request, "portal/collections_list.html", {
        "collections": qs, "search": search, "show_archived": show_archived,
    })


@staff_required
def archive_collection(request, pk):
    col = get_object_or_404(CollectionRecord, pk=pk)
    if request.method == "POST":
        col.is_archived = not col.is_archived
        col.save(update_fields=["is_archived"])
        action = "archived" if col.is_archived else "restored"
        messages.success(request, f"Collection {action}.")
    return redirect("portal_collections_list")


# ── Remittances ───────────────────────────────────────────────────────────────

@staff_required
def remittances_list(request):
    show_archived = request.GET.get("archived") == "1"
    qs = RemittanceRecord.objects.filter(is_archived=show_archived)
    status_filter = request.GET.get("status", "")
    if status_filter:
        qs = qs.filter(status=status_filter)
    return render(request, "portal/remittances_list.html", {
        "remittances": qs, "status_filter": status_filter, "show_archived": show_archived,
    })


@staff_required
def archive_remittance(request, pk):
    rem = get_object_or_404(RemittanceRecord, pk=pk)
    if request.method == "POST":
        rem.is_archived = not rem.is_archived
        rem.save(update_fields=["is_archived"])
        action = "archived" if rem.is_archived else "restored"
        messages.success(request, f"Remittance {action}.")
    return redirect("portal_remittances_list")


# ── Staff Records ─────────────────────────────────────────────────────────────

@staff_required
def staff_list(request):
    search = request.GET.get("q", "").strip()
    qs = StaffRecord.objects.all()
    if search:
        qs = qs.filter(
            Q(name__icontains=search) | Q(pf_no__icontains=search) |
            Q(phone__icontains=search) | Q(membership_no__icontains=search)
        )
    return render(request, "portal/staff_list.html", {"staff": qs, "search": search})


@staff_required
def staff_detail(request, pk):
    record = get_object_or_404(StaffRecord, pk=pk)
    return render(request, "portal/staff_detail.html", {"record": record})


@staff_required
def staff_import(request):
    if request.method == "POST":
        form = StaffImportForm(request.POST, request.FILES)
        if form.is_valid():
            result = _process_staff_import(request.FILES["file"])
            messages.success(
                request,
                f"Import complete — {result['created']} created, {result['updated']} updated, "
                f"{result['skipped']} skipped (invalid/duplicate)."
            )
            return redirect("portal_staff_list")
    else:
        form = StaffImportForm()
    return render(request, "portal/staff_import.html", {"form": form})


def _process_staff_import(uploaded_file):
    import openpyxl
    wb = openpyxl.load_workbook(uploaded_file, read_only=True, data_only=True)
    ws = wb.active

    created = updated = skipped = 0

    for row in ws.iter_rows(min_row=5, values_only=True):  # rows 1-4 are headers/title
        serial_no = row[0]
        if serial_no is None:
            continue  # blank row

        name = str(row[1] or "").strip()
        pf_no = str(row[2] or "").strip()
        membership_no = str(row[3] or "").strip()
        grade_level = str(row[4] or "").strip()
        land_use = str(row[5] or "").strip()
        plot_no = str(row[6] or "").strip()
        street_no = str(row[7] or "").strip()
        plot_size = str(row[8] or "").strip()
        house_no = str(row[9] or "").strip()
        remarks_subscribed = str(row[10] or "").strip()
        remarks_audit = str(row[11] or "").strip()
        remarks_allocated = str(row[12] or "").strip() if len(row) > 12 else ""
        remarks_received = str(row[13] or "").strip() if len(row) > 13 else ""
        raw_phone = str(row[14] or "").strip() if len(row) > 14 else ""

        if not pf_no or not name:
            skipped += 1
            continue

        # Validate + normalize phone
        normalized_phone = ""
        if raw_phone:
            try:
                parsed = phonenumbers.parse(raw_phone, "NG")
                if phonenumbers.is_valid_number(parsed):
                    normalized_phone = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
            except phonenumbers.NumberParseException:
                pass

        # Determine cooperative from membership_no prefix
        cooperative = ""
        mn_upper = membership_no.upper()
        for coop in ["UPIL", "SPEF", "PREME", "PREM"]:
            if coop in mn_upper:
                cooperative = coop.replace("PREM", "PREME")
                break

        defaults = {
            "serial_no": serial_no if isinstance(serial_no, int) else None,
            "name": name,
            "membership_no": membership_no,
            "grade_level": grade_level,
            "land_use": land_use,
            "plot_no": str(plot_no),
            "street_no": str(street_no),
            "plot_size": str(plot_size),
            "house_no": str(house_no),
            "cooperative": cooperative,
            "phone": normalized_phone,
            "remarks_subscribed": remarks_subscribed,
            "remarks_audit": remarks_audit,
            "remarks_allocated": remarks_allocated,
            "remarks_received": remarks_received,
        }

        staff, was_created = StaffRecord.objects.update_or_create(pf_no=pf_no, defaults=defaults)

        # Auto-create User account if phone is valid and no user yet
        if normalized_phone and not staff.linked_user_id:
            user, user_created = User.objects.get_or_create(
                phone=normalized_phone,
                defaults={"pf_no": pf_no, "is_active": True, "profile_complete": False},
            )
            if user_created:
                user.set_unusable_password()
                user.save()
            staff.linked_user = user
            staff.save(update_fields=["linked_user"])

        # Auto-create / update Land record if plot_no is present
        if plot_no:
            _sync_land_from_staff(staff)

        if was_created:
            created += 1
        else:
            updated += 1

    wb.close()
    return {"created": created, "updated": updated, "skipped": skipped}


def _sync_land_from_staff(staff):
    """Create or update a Land record from a StaffRecord's allocation data."""
    from decimal import Decimal, InvalidOperation

    # Map free-text land use to model choices
    land_use_map = {choice[1].lower(): choice[0] for choice in LAND_USE_CHOICES}
    raw_use = (staff.land_use or "").strip().lower()
    land_use_val = land_use_map.get(raw_use, "residential")

    # Convert plot_size string to Decimal
    try:
        plot_size_val = Decimal(staff.plot_size) if staff.plot_size else None
    except InvalidOperation:
        plot_size_val = None

    holder = staff.linked_user
    status = LAND_STATUS_ALLOCATED if holder else LAND_STATUS_AVAILABLE

    land_defaults = {
        "plot_no":        staff.plot_no,
        "street_no":      staff.street_no or "",
        "location":       staff.location or "",
        "plot_size":      plot_size_val,
        "land_use":       land_use_val,
        "current_holder": holder,
        "status":         status,
    }

    try:
        land = staff.land  # already linked
        for attr, val in land_defaults.items():
            setattr(land, attr, val)
        land.save()
    except Land.DoesNotExist:
        land = Land(staff_record=staff, **land_defaults)
        land.save()


# ── Portal Settings (contact info shown on public pages) ─────────────────────

@staff_required
def portal_settings_view(request):
    from django import forms as dj_forms

    _cls = "w-full px-3 py-2.5 border rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white"
    _ta  = _cls + " resize-none"

    ps = PortalSettings.get_solo()

    if request.method == "POST":
        ps.contact_phone   = request.POST.get("contact_phone", "").strip()
        ps.contact_email   = request.POST.get("contact_email", "").strip()
        ps.contact_address = request.POST.get("contact_address", "").strip()
        ps.office_hours    = request.POST.get("office_hours", "").strip()
        ps.save()
        messages.success(request, "Portal settings saved.")
        return redirect("portal_settings")

    return render(request, "portal/settings.html", {
        "ps": ps,
        "input_cls": _cls,
        "textarea_cls": _ta,
    })
