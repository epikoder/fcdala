from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import User, StaffRecord
from apps.portal.models import PortalSettings
from .models import (
    Land, LandLog,
    LAND_STATUS_CHOICES, LAND_USE_CHOICES, LOG_ACTION_CHOICES,
    PARTY_TYPE_CHOICES,
    ACTION_ALLOCATION, ACTION_TRANSFER, ACTION_REVOCATION,
    LAND_STATUS_AVAILABLE, LAND_STATUS_ALLOCATED, LAND_STATUS_REVOKED,
)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _staff_users():
    """All non-superuser staff users with related records pre-fetched."""
    return (
        User.objects
        .filter(is_active=True, is_superuser=False)
        .select_related("staff_record", "enrollment")
        .order_by("pf_no")
    )


def _user_display(user):
    """Return best human-readable name for a User (phone-based auth model)."""
    if user is None:
        return ""
    sr = getattr(user, "staff_record", None)
    if sr and sr.name:
        return sr.name
    rec = getattr(user, "enrollment", None)
    if rec and rec.first_name:
        return rec.full_name or user.phone
    return user.phone


def _staff_option_label(user):
    """
    Full label for a staff dropdown option:
    e.g. "Aliyu Ibrahim Musa — GL-14 · PF/C001"
    """
    name = _user_display(user)
    parts = [name]
    sr = getattr(user, "staff_record", None)
    rec = getattr(user, "enrollment", None)
    # Grade level
    gl = (sr.grade_level if sr else "") or (rec.grade_level if rec else "")
    if gl:
        parts.append(f"GL-{gl}")
    # PF number
    pf = user.pf_no or (sr.pf_no if sr else "") or (rec.pf_no if rec else "")
    if pf:
        parts.append(pf)
    return " · ".join(parts) if len(parts) > 1 else name


# ── Portal: Land List ──────────────────────────────────────────────────────────

@login_required
def land_list(request):
    show_archived = request.GET.get("archived") == "1"
    q = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "")

    qs = Land.objects.select_related("current_holder", "staff_record").filter(is_archived=show_archived)

    if q:
        qs = qs.filter(
            Q(plot_no__icontains=q) |
            Q(location__icontains=q) |
            Q(verification_code__icontains=q) |
            Q(current_holder__pf_no__icontains=q)
        )
    if status_filter:
        qs = qs.filter(status=status_filter)

    context = {
        "lands": qs,
        "show_archived": show_archived,
        "q": q,
        "status_filter": status_filter,
        "status_choices": LAND_STATUS_CHOICES,
        "total": Land.objects.filter(is_archived=False).count(),
        "archived_count": Land.objects.filter(is_archived=True).count(),
    }
    return render(request, "lands/land_list.html", context)


# ── Portal: Land Detail + Timeline ────────────────────────────────────────────

@login_required
def land_detail(request, pk):
    land = get_object_or_404(Land.objects.select_related("current_holder", "staff_record"), pk=pk)
    logs = land.logs.select_related("from_user", "to_user", "logged_by").order_by("transaction_date", "created_at")
    raw_users = _staff_users()
    staff_users = [(u, _staff_option_label(u)) for u in raw_users]
    context = {
        "land": land,
        "logs": logs,
        "staff_users": staff_users,
        "log_action_choices": LOG_ACTION_CHOICES,
        "party_type_choices": PARTY_TYPE_CHOICES,
    }
    return render(request, "lands/land_detail.html", context)


# ── Portal: Add Land ───────────────────────────────────────────────────────────

@login_required
def land_add(request):
    raw_users = _staff_users()
    staff_users = [(u, _staff_option_label(u)) for u in raw_users]
    staff_records = StaffRecord.objects.filter(land__isnull=True)  # unlinked records

    if request.method == "POST":
        p = request.POST
        land = Land(
            plot_no    = p.get("plot_no", "").strip(),
            street_no  = p.get("street_no", "").strip(),
            location   = p.get("location", "").strip(),
            land_use   = p.get("land_use", "residential"),
            description= p.get("description", "").strip(),
        )
        size = p.get("plot_size", "").strip()
        if size:
            try:
                land.plot_size = float(size)
            except ValueError:
                pass

        # Link staff record if provided
        sr_id = p.get("staff_record_id")
        if sr_id:
            try:
                land.staff_record = StaffRecord.objects.get(pk=sr_id)
            except StaffRecord.DoesNotExist:
                pass

        land.status = LAND_STATUS_AVAILABLE
        land.save()

        # Auto-create allocation log if assigning to staff immediately
        holder_id = p.get("initial_holder")
        alloc_date = p.get("allocation_date") or str(timezone.now().date())
        alloc_notes = p.get("allocation_notes", "").strip()
        if holder_id:
            try:
                holder = User.objects.get(pk=holder_id)
                land.current_holder = holder
                land.status = LAND_STATUS_ALLOCATED
                land.save(update_fields=["current_holder", "status"])
                LandLog.objects.create(
                    land=land,
                    action=ACTION_ALLOCATION,
                    transaction_date=alloc_date,
                    from_party_type="government",
                    from_party_name="Federal Government (FCDA)",
                    to_party_type="staff",
                    to_party_name=_user_display(holder),
                    to_user=holder,
                    notes=alloc_notes or "Initial allocation",
                    logged_by=request.user,
                )
            except User.DoesNotExist:
                pass

        messages.success(request, f"Land Plot {land.plot_no} created. Verification code: {land.verification_code}")
        return redirect("portal_land_detail", pk=land.pk)

    context = {
        "staff_users": staff_users,
        "staff_records": staff_records,
        "land_use_choices": LAND_USE_CHOICES,
    }
    return render(request, "lands/land_add.html", context)


# ── Portal: Add Log Entry ──────────────────────────────────────────────────────

@login_required
@require_POST
def land_add_log(request, pk):
    land = get_object_or_404(Land, pk=pk)
    p = request.POST

    action           = p.get("action", "")
    transaction_date = p.get("transaction_date") or str(timezone.now().date())
    from_party_type  = p.get("from_party_type", "government")
    from_party_name  = p.get("from_party_name", "").strip()
    to_party_type    = p.get("to_party_type", "staff")
    to_party_name    = p.get("to_party_name", "").strip()
    notes            = p.get("notes", "").strip()
    consideration    = p.get("consideration", "").strip()

    from_user_id = p.get("from_user_id")
    to_user_id   = p.get("to_user_id")

    from_user = None
    to_user   = None
    try:
        if from_user_id:
            from_user = User.objects.get(pk=from_user_id)
    except User.DoesNotExist:
        pass
    try:
        if to_user_id:
            to_user = User.objects.get(pk=to_user_id)
    except User.DoesNotExist:
        pass

    log = LandLog(
        land             = land,
        action           = action,
        transaction_date = transaction_date,
        from_party_type  = from_party_type,
        from_party_name  = from_party_name or _user_display(from_user),
        from_user        = from_user,
        to_party_type    = to_party_type,
        to_party_name    = to_party_name or _user_display(to_user),
        to_user          = to_user,
        notes            = notes,
        logged_by        = request.user,
    )
    if consideration:
        try:
            log.consideration = float(consideration)
        except ValueError:
            pass
    if request.FILES.get("document"):
        log.document = request.FILES["document"]

    log.save()

    # Update land status and holder based on action
    if action == ACTION_ALLOCATION:
        land.status = LAND_STATUS_ALLOCATED
        if to_user:
            land.current_holder = to_user
    elif action == ACTION_TRANSFER:
        land.status = "transferred"
        if to_user:
            land.current_holder = to_user
    elif action == "sale":
        land.status = "sold"
        land.current_holder = None
    elif action == "lease":
        land.status = "leased"
        land.lessee_name    = to_party_name or _user_display(to_user)
        land.lessee_contact = p.get("lessee_contact", "").strip()
        land.lease_start    = p.get("lease_start") or None
        land.lease_end      = p.get("lease_end") or None
    elif action == "lease_end":
        land.status = LAND_STATUS_ALLOCATED if land.current_holder else LAND_STATUS_AVAILABLE
        land.lessee_name = land.lessee_contact = ""
        land.lease_start = land.lease_end = None
    elif action == ACTION_REVOCATION:
        land.status = LAND_STATUS_REVOKED
        land.current_holder = None
    elif action == "dispute_raised":
        land.status = "disputed"
    elif action == "dispute_resolved":
        # Restore previous status from last non-dispute log
        last = land.logs.exclude(action__in=["dispute_raised", "dispute_resolved"]).last()
        if last:
            _status_map = {
                ACTION_ALLOCATION: LAND_STATUS_ALLOCATED,
                ACTION_TRANSFER:   "transferred",
                "sale":            "sold",
                "lease":           "leased",
            }
            land.status = _status_map.get(last.action, LAND_STATUS_ALLOCATED)
        else:
            land.status = LAND_STATUS_AVAILABLE

    land.save()

    messages.success(request, f"Log entry added: {log.get_action_display()}")
    return redirect("portal_land_detail", pk=land.pk)


# ── Portal: Archive Toggle ─────────────────────────────────────────────────────

@login_required
@require_POST
def land_archive(request, pk):
    land = get_object_or_404(Land, pk=pk)
    land.is_archived = not land.is_archived
    land.save(update_fields=["is_archived"])
    action = "archived" if land.is_archived else "restored"
    messages.success(request, f"Land Plot {land.plot_no} {action}.")
    return redirect("portal_land_list")


# ── Public: Land Verification ──────────────────────────────────────────────────

def land_verify(request):
    """
    Public page. Anyone can search a land by verification code or plot number.
    Shows land status, physical details, current staff holder (no photo),
    and the full transaction timeline.
    """
    land   = None
    logs   = []
    error  = None
    query  = request.GET.get("q", "").strip()

    if query:
        land = (
            Land.objects
            .select_related("current_holder", "staff_record")
            .filter(
                Q(verification_code__iexact=query) |
                Q(plot_no__iexact=query)
            )
            .first()
        )
        if land:
            logs = land.logs.select_related("from_user", "to_user").order_by("transaction_date", "created_at")
        else:
            error = "No land record found for that code or plot number."

    portal_settings = PortalSettings.get_solo()

    return render(request, "lands/land_verify.html", {
        "query": query,
        "land": land,
        "logs": logs,
        "error": error,
        "portal_settings": portal_settings,
    })
