from django.db import models
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from businesses.models import Business


class Bot(models.Model):
    TONE_CHOICES = [
        ("professional", _("Professional")),
        ("friendly", _("Friendly")),
        ("concise", _("Concise")),
    ]

    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="bots", verbose_name=_("Business"))
    name = models.CharField(_("Name"), max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    is_active = models.BooleanField(_("Active"), default=False)
    greeting = models.TextField(_("Greeting"), default="Hello! How can I help you today?")
    fallback_message = models.TextField(
        _("Fallback message"),
        default="I'm sorry, I don't have information on that. Please contact us directly.",
    )
    tone = models.CharField(_("Tone"), max_length=20, choices=TONE_CHOICES, default="professional")
    # 3 starter questions drafted alongside the AI FAQ generation; shown as
    # clickable chips on the public chat page. Empty until generated/approved.
    suggested_questions = models.JSONField(default=list, blank=True)
    # Optional contact number appended to the fallback message. Blank = omit.
    contact_phone = models.CharField(_("Contact phone"), max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def fallback_with_contact(self):
        """The fallback message, with a contact line appended when a phone is
        set. Pure string logic — no engine matching, no external calls."""
        message = self.fallback_message
        phone = (self.contact_phone or "").strip()
        if phone:
            return f"{message} You can also reach our team directly at {phone}."
        return message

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
    question = models.CharField(_("Question"), max_length=500)
    answer = models.TextField(_("Answer"))
    embedding = models.JSONField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["question"]
        verbose_name_plural = "knowledge entries"

    def __str__(self):
        return self.question[:80]
