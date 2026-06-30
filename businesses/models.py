from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Business(models.Model):
    INDUSTRY_CHOICES = [
        ("retail", _("Retail")),
        ("hospitality", _("Hospitality")),
        ("healthcare", _("Healthcare")),
        ("education", _("Education")),
        ("technology", _("Technology")),
        ("legal", _("Legal")),
        ("finance", _("Finance")),
        ("real_estate", _("Real Estate")),
        ("other", _("Other")),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="businesses",
    )
    name = models.CharField(_("Name"), max_length=200)
    industry = models.CharField(_("Industry"), max_length=50, choices=INDUSTRY_CHOICES, default="other")
    description = models.TextField(_("Description"), blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "businesses"

    def __str__(self):
        return self.name
