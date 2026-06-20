from django.conf import settings
from django.db import models


class Business(models.Model):
    INDUSTRY_CHOICES = [
        ("retail", "Retail"),
        ("hospitality", "Hospitality"),
        ("healthcare", "Healthcare"),
        ("education", "Education"),
        ("technology", "Technology"),
        ("legal", "Legal"),
        ("finance", "Finance"),
        ("real_estate", "Real Estate"),
        ("other", "Other"),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="businesses",
    )
    name = models.CharField(max_length=200)
    industry = models.CharField(max_length=50, choices=INDUSTRY_CHOICES, default="other")
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "businesses"

    def __str__(self):
        return self.name
