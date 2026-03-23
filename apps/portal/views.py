import secrets
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.db.models import Q, Count
from django.core.mail import send_mail
from django.conf import settings

from apps.accounts.models import EnrollmentRecord, User, STATUS_PENDING, STATUS_APPROVED, STATUS_REJECTED
from apps.applications.models import LandApplication
from apps.payments.models import CollectionRecord, RemittanceRecord


def staff_required(view_func):
    decorated = login_required(
        user_passes_test(lambda u: u.is_staff, login_url="/login/")(view_func),
        login_url="/login/",
    )
    return decorated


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
    }
    recent_enrollments = EnrollmentRecord.objects.order_by("-created_at")[:5]
    return render(request, "portal/dashboard.html", {"stats": stats, "recent_enrollments": recent_enrollments})


@staff_required
def enrollment_list(request):
    qs = EnrollmentRecord.objects.all()
    # Filters
    status_filter = request.GET.get("status", "")
    cooperative_filter = request.GET.get("cooperative", "")
    cmn_filter = request.GET.get("cmn", "").strip()
    search = request.GET.get("q", "").strip()

    if status_filter:
        qs = qs.filter(status=status_filter)
    if cooperative_filter:
        qs = qs.filter(cooperative=cooperative_filter)
    if cmn_filter:
        qs = qs.filter(cmn__icontains=cmn_filter)
    if search:
        qs = qs.filter(
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(email__icontains=search) |
            Q(pf_no__icontains=search)
        )

    ctx = {
        "enrollments": qs,
        "status_filter": status_filter,
        "cooperative_filter": cooperative_filter,
        "cmn_filter": cmn_filter,
        "search": search,
        "cooperative_choices": settings.PROJECT_CONFIG["COOPERATIVE_CHOICES"],
    }
    return render(request, "portal/enrollment_list.html", ctx)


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
        # Create user account
        temp_password = secrets.token_urlsafe(12)
        user = User.objects.create_user(
            email=enrollment.email,
            password=temp_password,
            is_active=True,
        )
        enrollment.status = STATUS_APPROVED
        enrollment.linked_user = user
        enrollment.rejection_reason = ""
        enrollment.save()

        # Send credentials email
        send_mail(
            subject=f"[{settings.PROJECT_CONFIG['PROJECT_NAME']}] Enrollment Approved — Your Login Credentials",
            message=(
                f"Dear {enrollment.full_name},\n\n"
                f"Your enrollment has been approved.\n\n"
                f"Login at: {request.build_absolute_uri('/login/')}\n"
                f"Email: {enrollment.email}\n"
                f"Temporary Password: {temp_password}\n\n"
                f"Please change your password after first login.\n\n"
                f"Regards,\n{settings.PROJECT_CONFIG['PROJECT_NAME']} Team"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[enrollment.email],
            fail_silently=True,
        )
        messages.success(request, f"Enrollment approved. Login credentials sent to {enrollment.email}.")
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
        messages.error(request, f"Enrollment rejected.")
        return redirect("portal_enrollment_detail", pk=pk)

    return render(request, "portal/enrollment_reject_confirm.html", {"enrollment": enrollment})


@staff_required
def applications_list(request):
    qs = LandApplication.objects.select_related("enrollment")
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
    })


@staff_required
def application_detail(request, pk):
    application = get_object_or_404(LandApplication.objects.select_related("enrollment"), pk=pk)
    return render(request, "portal/application_detail.html", {"application": application})


@staff_required
def collections_list(request):
    qs = CollectionRecord.objects.select_related("application__enrollment")
    search = request.GET.get("q", "").strip()
    if search:
        qs = qs.filter(
            Q(receipt_no__icontains=search) |
            Q(application__enrollment__last_name__icontains=search)
        )
    return render(request, "portal/collections_list.html", {"collections": qs, "search": search})


@staff_required
def remittances_list(request):
    qs = RemittanceRecord.objects.all()
    status_filter = request.GET.get("status", "")
    if status_filter:
        qs = qs.filter(status=status_filter)
    return render(request, "portal/remittances_list.html", {
        "remittances": qs,
        "status_filter": status_filter,
    })
