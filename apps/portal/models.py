from django.db import models


class PortalSettings(models.Model):
    """Singleton — always use PortalSettings.get_solo()."""
    contact_phone = models.CharField(max_length=30, blank=True, help_text="Public enquiry phone number")
    contact_email = models.EmailField(blank=True, help_text="Public enquiry e-mail address")
    contact_address = models.TextField(blank=True, help_text="Physical office address")
    office_hours = models.CharField(
        max_length=200, blank=True, default="Monday \u2013 Friday, 8:00 am \u2013 5:00 pm"
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Portal Settings"

    def __str__(self):
        return "Portal Settings"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1, defaults={
            "contact_phone": "",
            "contact_email": "",
            "contact_address": "",
        })
        return obj
