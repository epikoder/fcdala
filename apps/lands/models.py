import uuid
from django.db import models
from django.conf import settings


# ── Constants ──────────────────────────────────────────────────────────────────

LAND_STATUS_AVAILABLE   = "available"
LAND_STATUS_ALLOCATED   = "allocated"
LAND_STATUS_LEASED      = "leased"
LAND_STATUS_SOLD        = "sold"
LAND_STATUS_TRANSFERRED = "transferred"
LAND_STATUS_DISPUTED    = "disputed"
LAND_STATUS_REVOKED     = "revoked"

LAND_STATUS_CHOICES = [
    (LAND_STATUS_AVAILABLE,   "Available"),
    (LAND_STATUS_ALLOCATED,   "Allocated to Staff"),
    (LAND_STATUS_LEASED,      "Leased"),
    (LAND_STATUS_SOLD,        "Sold"),
    (LAND_STATUS_TRANSFERRED, "Transferred"),
    (LAND_STATUS_DISPUTED,    "Disputed"),
    (LAND_STATUS_REVOKED,     "Revoked"),
]

LAND_USE_RESIDENTIAL  = "residential"
LAND_USE_COMMERCIAL   = "commercial"
LAND_USE_INDUSTRIAL   = "industrial"
LAND_USE_MIXED        = "mixed"
LAND_USE_AGRICULTURAL = "agricultural"
LAND_USE_INSTITUTIONAL= "institutional"

LAND_USE_CHOICES = [
    (LAND_USE_RESIDENTIAL,  "Residential"),
    (LAND_USE_COMMERCIAL,   "Commercial"),
    (LAND_USE_INDUSTRIAL,   "Industrial"),
    (LAND_USE_MIXED,        "Mixed Use"),
    (LAND_USE_AGRICULTURAL, "Agricultural"),
    (LAND_USE_INSTITUTIONAL,"Institutional"),
]

PARTY_GOVERNMENT = "government"
PARTY_STAFF      = "staff"
PARTY_CLIENT     = "client"
PARTY_CIVILIAN   = "civilian"

PARTY_TYPE_CHOICES = [
    (PARTY_GOVERNMENT, "Federal Government (FCDA)"),
    (PARTY_STAFF,      "FCDA Staff"),
    (PARTY_CLIENT,     "Business / Corporate Client"),
    (PARTY_CIVILIAN,   "Civilian / Private Individual"),
]

ACTION_ALLOCATION  = "allocation"
ACTION_TRANSFER    = "transfer"
ACTION_SALE        = "sale"
ACTION_LEASE       = "lease"
ACTION_LEASE_END   = "lease_end"
ACTION_REVOCATION  = "revocation"
ACTION_UPDATE      = "administrative_update"
ACTION_DISPUTE     = "dispute_raised"
ACTION_RESOLVE     = "dispute_resolved"

LOG_ACTION_CHOICES = [
    (ACTION_ALLOCATION, "Allocation (Gov → Staff)"),
    (ACTION_TRANSFER,   "Transfer (Staff → Staff)"),
    (ACTION_SALE,       "Sale"),
    (ACTION_LEASE,      "Lease"),
    (ACTION_LEASE_END,  "Lease Ended / Returned"),
    (ACTION_REVOCATION, "Revocation (Returned to Gov)"),
    (ACTION_UPDATE,     "Administrative Update"),
    (ACTION_DISPUTE,    "Dispute Raised"),
    (ACTION_RESOLVE,    "Dispute Resolved"),
]

ACTION_COLORS = {
    ACTION_ALLOCATION: "#1a3a6e",
    ACTION_TRANSFER:   "#2563eb",
    ACTION_SALE:       "#0a6e3f",
    ACTION_LEASE:      "#c9a84c",
    ACTION_LEASE_END:  "#94a3b8",
    ACTION_REVOCATION: "#dc2626",
    ACTION_UPDATE:     "#64748b",
    ACTION_DISPUTE:    "#ea580c",
    ACTION_RESOLVE:    "#16a34a",
}


# ── Land ───────────────────────────────────────────────────────────────────────

class Land(models.Model):
    """
    Represents a single plot of government land.
    The verification_code is the public-facing reference.
    """

    # Public verification
    verification_code = models.CharField(
        max_length=16, unique=True, editable=False,
        help_text="Auto-generated code used for public land verification."
    )

    # Physical details
    plot_no     = models.CharField(max_length=50)
    street_no   = models.CharField(max_length=50, blank=True)
    location    = models.CharField(max_length=200)
    plot_size   = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                      help_text="Plot size in square metres")
    land_use    = models.CharField(max_length=30, choices=LAND_USE_CHOICES, default=LAND_USE_RESIDENTIAL)
    description = models.TextField(blank=True)

    # Status & ownership
    status          = models.CharField(max_length=20, choices=LAND_STATUS_CHOICES, default=LAND_STATUS_AVAILABLE)
    current_holder  = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="lands_held",
        help_text="FCDA staff member currently holding this land."
    )
    # For leases: external party details
    lessee_name     = models.CharField(max_length=200, blank=True)
    lessee_contact  = models.CharField(max_length=100, blank=True)
    lease_start     = models.DateField(null=True, blank=True)
    lease_end       = models.DateField(null=True, blank=True)

    # Linked to original staff record (from import pipeline)
    staff_record    = models.OneToOneField(
        "accounts.StaffRecord", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="land"
    )

    is_archived     = models.BooleanField(default=False)
    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["location", "plot_no"]
        verbose_name = "Land"
        verbose_name_plural = "Lands"

    def __str__(self):
        return f"Plot {self.plot_no} — {self.location}"

    def save(self, *args, **kwargs):
        if not self.verification_code:
            self.verification_code = self._generate_code()
        super().save(*args, **kwargs)

    @staticmethod
    def _generate_code():
        """Generate a human-readable 12-char verification code: FCDA-XXXX-XXXX"""
        raw = uuid.uuid4().hex[:8].upper()
        return f"FCDA-{raw[:4]}-{raw[4:]}"

    def get_status_color(self):
        colors = {
            LAND_STATUS_AVAILABLE:   "#16a34a",
            LAND_STATUS_ALLOCATED:   "#1a3a6e",
            LAND_STATUS_LEASED:      "#c9a84c",
            LAND_STATUS_SOLD:        "#0a6e3f",
            LAND_STATUS_TRANSFERRED: "#2563eb",
            LAND_STATUS_DISPUTED:    "#ea580c",
            LAND_STATUS_REVOKED:     "#dc2626",
        }
        return colors.get(self.status, "#64748b")


# ── Land Log (Audit Trail) ─────────────────────────────────────────────────────

class LandLog(models.Model):
    """
    Immutable audit trail entry. Tracks every change in land ownership,
    status or administrative update.
    Created by admin users; never edited after creation.
    """

    land            = models.ForeignKey(Land, on_delete=models.CASCADE, related_name="logs")
    action          = models.CharField(max_length=30, choices=LOG_ACTION_CHOICES)
    transaction_date= models.DateField(help_text="Date the transaction occurred")

    # From party
    from_party_type = models.CharField(max_length=20, choices=PARTY_TYPE_CHOICES, default=PARTY_GOVERNMENT)
    from_party_name = models.CharField(max_length=200, blank=True,
                                       help_text="Name of transferring party. Leave blank for 'Federal Government (FCDA)'.")
    from_user       = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="land_logs_from"
    )

    # To party
    to_party_type   = models.CharField(max_length=20, choices=PARTY_TYPE_CHOICES, default=PARTY_STAFF)
    to_party_name   = models.CharField(max_length=200, blank=True,
                                       help_text="Name of receiving party.")
    to_user         = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="land_logs_to"
    )

    # Supporting details
    consideration   = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True,
                                          help_text="Amount paid (if sale/lease). Leave blank for allocations.")
    notes           = models.TextField(blank=True)
    document        = models.FileField(upload_to="land_docs/%Y/%m/", null=True, blank=True,
                                       help_text="Optional supporting document (deed, agreement, etc.)")

    # Meta
    logged_by       = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True,
        on_delete=models.SET_NULL, related_name="land_logs_created"
    )
    created_at      = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["transaction_date", "created_at"]
        verbose_name = "Land Log"
        verbose_name_plural = "Land Logs"

    def __str__(self):
        return f"{self.get_action_display()} — {self.land} ({self.transaction_date})"

    @property
    def action_color(self):
        return ACTION_COLORS.get(self.action, "#64748b")

    # ── Admin view: name + PF number ─────────────────────────────────────────
    def from_display(self):
        if self.from_user:
            name = self.from_user.get_full_name()
            pf = self.from_user.get_display_id()
            return f"{name} ({pf})" if pf and name != "FCDA Staff" else name
        if self.from_party_name:
            return self.from_party_name
        return self.get_from_party_type_display()

    def to_display(self):
        if self.to_user:
            name = self.to_user.get_full_name()
            pf = self.to_user.get_display_id()
            return f"{name} ({pf})" if pf and name != "FCDA Staff" else name
        if self.to_party_name:
            return self.to_party_name
        return self.get_to_party_type_display()

    # ── Public view: name only, no PF ────────────────────────────────────────
    def from_display_public(self):
        if self.from_user:
            return self.from_user.get_full_name()
        if self.from_party_name:
            return self.from_party_name
        return self.get_from_party_type_display()

    def to_display_public(self):
        if self.to_user:
            return self.to_user.get_full_name()
        if self.to_party_name:
            return self.to_party_name
        return self.get_to_party_type_display()
