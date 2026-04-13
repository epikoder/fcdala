import phonenumbers
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


def normalize_phone(phone: str) -> str:
    """Normalize to E.164 format, defaulting to Nigeria (+234)."""
    try:
        parsed = phonenumbers.parse(phone, "NG")
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except phonenumbers.NumberParseException:
        pass
    return phone


class UserManager(BaseUserManager):
    def create_user(self, phone, password=None, **extra_fields):
        if not phone:
            raise ValueError("Phone number is required")
        phone = normalize_phone(phone)
        user = self.model(phone=phone, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("profile_complete", True)
        return self.create_user(phone, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    phone = models.CharField(max_length=20, unique=True)
    pf_no = models.CharField(max_length=50, unique=True, blank=True, null=True)
    email = models.EmailField(blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    profile_complete = models.BooleanField(default=False)
    date_joined = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = []

    def __str__(self):
        return self.phone

    def get_full_name(self):
        """Return the best human-readable name. Never exposes phone number."""
        # Try linked staff record first (pre-imported)
        sr = getattr(self, "staff_record", None)
        if sr and sr.name:
            return sr.name.title()
        # Try completed enrollment record
        rec = getattr(self, "enrollment", None)
        if rec and rec.first_name:
            parts = [rec.first_name, getattr(rec, "middle_name", ""), rec.last_name]
            name = " ".join(p for p in parts if p).strip()
            if name:
                return name
        # Never fall back to phone — use a safe placeholder
        return "FCDA Staff"

    def get_short_name(self):
        sr = getattr(self, "staff_record", None)
        if sr and sr.name:
            return sr.name.split()[0].title()
        rec = getattr(self, "enrollment", None)
        if rec and rec.first_name:
            return rec.first_name
        return "Staff"

    def get_display_id(self):
        """Return PF number or staff record ID for identification."""
        if self.pf_no:
            return self.pf_no
        sr = getattr(self, "staff_record", None)
        if sr and sr.pf_no:
            return sr.pf_no
        return f"ID#{self.pk}"


STATUS_PENDING = "pending"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"
ENROLLMENT_STATUS_CHOICES = [
    (STATUS_PENDING, "Pending Review"),
    (STATUS_APPROVED, "Approved"),
    (STATUS_REJECTED, "Rejected"),
]


class EnrollmentRecord(models.Model):
    """Stores all 4 onboarding steps progressively."""
    # Meta
    status = models.CharField(max_length=20, choices=ENROLLMENT_STATUS_CHOICES, default=STATUS_PENDING)
    step_completed = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    rejection_reason = models.TextField(blank=True)
    is_archived = models.BooleanField(default=False)
    linked_user = models.OneToOneField(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="enrollment"
    )

    # Step 1: Personal Identity
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20)
    membership = models.CharField(max_length=20, blank=True)
    cooperative = models.CharField(max_length=10, blank=True)
    cmn = models.CharField(max_length=50, blank=True, verbose_name="Cooperative Membership No. (CMN)")

    # Step 2: Employment Details
    pf_no = models.CharField(max_length=50, blank=True, verbose_name="PF No. (Pension File No.)")
    department = models.CharField(max_length=200, blank=True)
    grade_level = models.CharField(max_length=10, blank=True)
    ippis_no = models.CharField(max_length=50, verbose_name="IPPIS No.", blank=True)
    housing_mortgage_no = models.CharField(max_length=50, blank=True, verbose_name="Housing Mortgage No.")

    # Step 3: Next of Kin
    nok_name = models.CharField(max_length=200, blank=True, verbose_name="Next of Kin Name")
    nok_phone = models.CharField(max_length=20, blank=True, verbose_name="Next of Kin Phone")
    nok_relationship = models.CharField(max_length=100, blank=True)
    nok_address = models.TextField(blank=True, verbose_name="Next of Kin Address")

    # Step 4: ID Verification
    id_card_type = models.CharField(max_length=30, blank=True)
    id_card_number = models.CharField(max_length=100, blank=True, verbose_name="ID Card Number")
    id_card_upload = models.FileField(upload_to="id_cards/", blank=True, verbose_name="ID Card Upload")
    face_capture = models.ImageField(upload_to="face_captures/", blank=True, verbose_name="Photo / Face Capture")

    class Meta:
        verbose_name = "Enrollment Record"
        verbose_name_plural = "Enrollment Records"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.last_name}, {self.first_name} — {self.cooperative} / {self.cmn}"

    @property
    def full_name(self):
        parts = [self.first_name, self.middle_name, self.last_name]
        return " ".join(p for p in parts if p)

    @property
    def is_complete(self):
        return self.step_completed >= 4

    def get_status_badge_class(self):
        return {
            STATUS_PENDING: "badge-warning",
            STATUS_APPROVED: "badge-success",
            STATUS_REJECTED: "badge-error",
        }.get(self.status, "badge-neutral")


class StaffRecord(models.Model):
    """Pre-imported staff data from xlsx. Acts as enrollment gate."""
    serial_no = models.PositiveIntegerField(null=True, blank=True)
    name = models.CharField(max_length=200)
    pf_no = models.CharField(max_length=50, unique=True)
    membership_no = models.CharField(max_length=100, blank=True)
    grade_level = models.CharField(max_length=10, blank=True)
    land_use = models.CharField(max_length=200, blank=True)
    plot_no = models.CharField(max_length=50, blank=True)
    street_no = models.CharField(max_length=50, blank=True)
    plot_size = models.CharField(max_length=50, blank=True, verbose_name="Plot Size (sq m)")
    house_no = models.CharField(max_length=50, blank=True)
    cooperative = models.CharField(max_length=20, blank=True)
    location = models.CharField(max_length=200, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    remarks_subscribed = models.CharField(max_length=50, blank=True)
    remarks_audit = models.CharField(max_length=50, blank=True)
    remarks_allocated = models.CharField(max_length=50, blank=True)
    remarks_received = models.CharField(max_length=50, blank=True)
    imported_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    linked_user = models.OneToOneField(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="staff_record"
    )

    class Meta:
        verbose_name = "Staff Record"
        verbose_name_plural = "Staff Records"
        ordering = ["serial_no", "name"]

    def __str__(self):
        return f"{self.name} ({self.pf_no})"
