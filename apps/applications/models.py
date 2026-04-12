from django.db import models
from apps.accounts.models import EnrollmentRecord, User

APPLICATION_STATUS_CHOICES = [
    ("pending", "Pending"),
    ("under_review", "Under Review"),
    ("allocated", "Allocated"),
    ("rejected", "Rejected"),
]


class LandApplication(models.Model):
    enrollment = models.ForeignKey(
        EnrollmentRecord, on_delete=models.PROTECT, related_name="land_applications"
    )
    application_ref = models.CharField(max_length=30, unique=True, editable=False)
    plot_type = models.CharField(max_length=100)
    plot_size = models.CharField(max_length=50)
    preferred_location = models.CharField(max_length=200)
    status = models.CharField(max_length=20, choices=APPLICATION_STATUS_CHOICES, default="pending")
    allocated_plot_no = models.CharField(max_length=50, blank=True)
    allocated_location = models.CharField(max_length=200, blank=True)
    date_applied = models.DateTimeField(auto_now_add=True)
    date_allocated = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    is_archived = models.BooleanField(default=False)
    processed_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="processed_applications"
    )

    class Meta:
        ordering = ["-date_applied"]
        verbose_name = "Land Application"
        verbose_name_plural = "Land Applications"

    def __str__(self):
        return f"{self.application_ref} — {self.enrollment.full_name}"

    def save(self, *args, **kwargs):
        if not self.application_ref:
            import uuid
            self.application_ref = f"APP-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    def get_status_badge_class(self):
        return {
            "pending": "badge-warning",
            "under_review": "badge-info",
            "allocated": "badge-success",
            "rejected": "badge-error",
        }.get(self.status, "badge-neutral")
