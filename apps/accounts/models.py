from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=False)  # Activated only after admin approval
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    def __str__(self):
        return self.email


STATUS_PENDING = "pending"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"
ENROLLMENT_STATUS_CHOICES = [
    (STATUS_PENDING, "Pending Review"),
    (STATUS_APPROVED, "Approved"),
    (STATUS_REJECTED, "Rejected"),
]


class EnrollmentRecord(models.Model):
    """
    Stores all 4 signup steps progressively.
    A User account is only created when admin approves.
    """
    # Meta
    status = models.CharField(max_length=20, choices=ENROLLMENT_STATUS_CHOICES, default=STATUS_PENDING)
    step_completed = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    rejection_reason = models.TextField(blank=True)
    linked_user = models.OneToOneField(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="enrollment"
    )

    # Step 1: Personal Identity
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20)
    membership = models.CharField(max_length=20)
    cooperative = models.CharField(max_length=10)
    cmn = models.CharField(max_length=50, verbose_name="Cooperative Membership No. (CMN)")

    # Step 2: Employment Details
    pf_no = models.CharField(max_length=50, verbose_name="PF No. (Pension File No.)", blank=True)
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
