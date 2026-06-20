from django.db import models
from django.utils.text import slugify

from businesses.models import Business


class Bot(models.Model):
    TONE_CHOICES = [
        ("professional", "Professional"),
        ("friendly", "Friendly"),
        ("concise", "Concise"),
    ]

    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="bots")
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    is_active = models.BooleanField(default=False)
    greeting = models.TextField(default="Hello! How can I help you today?")
    fallback_message = models.TextField(
        default="I'm sorry, I don't have information on that. Please contact us directly."
    )
    tone = models.CharField(max_length=20, choices=TONE_CHOICES, default="professional")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)
            slug = base or "bot"
            n = 1
            while Bot.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.business.name})"

    def get_public_url(self):
        from django.urls import reverse
        return reverse("bot-page", kwargs={"slug": self.slug})


class KnowledgeEntry(models.Model):
    bot = models.ForeignKey(Bot, on_delete=models.CASCADE, related_name="knowledge_entries")
    question = models.CharField(max_length=500)
    answer = models.TextField()
    embedding = models.JSONField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["question"]
        verbose_name_plural = "knowledge entries"

    def __str__(self):
        return self.question[:80]
