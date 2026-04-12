from django.db import models
from apps.accounts.models import User
from apps.applications.models import LandApplication


class CollectionRecord(models.Model):
    """Money received from applicants (fees, charges)."""
    application = models.ForeignKey(
        LandApplication, on_delete=models.PROTECT, related_name="collections"
    )
    receipt_no = models.CharField(max_length=50, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_date = models.DateField()
    payment_method = models.CharField(max_length=50)
    bank_name = models.CharField(max_length=100, blank=True)
    teller_no = models.CharField(max_length=50, blank=True)
    narration = models.TextField(blank=True)
    is_archived = models.BooleanField(default=False)
    recorded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-payment_date"]
        verbose_name = "Collection Record"

    def __str__(self):
        return f"{self.receipt_no} — ₦{self.amount:,.2f}"


class RemittanceRecord(models.Model):
    """Money remitted/disbursed to relevant agencies."""
    REMITTANCE_STATUS_CHOICES = [
        ("pending", "Pending"),
        ("completed", "Completed"),
        ("reversed", "Reversed"),
    ]

    remittance_ref = models.CharField(max_length=50, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    remittance_date = models.DateField()
    recipient_agency = models.CharField(max_length=200)
    collection = models.ForeignKey(
        CollectionRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="remittances"
    )
    status = models.CharField(max_length=20, choices=REMITTANCE_STATUS_CHOICES, default="pending")
    notes = models.TextField(blank=True)
    is_archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    class Meta:
        ordering = ["-remittance_date"]
        verbose_name = "Remittance Record"

    def __str__(self):
        return f"{self.remittance_ref} — {self.recipient_agency}"
