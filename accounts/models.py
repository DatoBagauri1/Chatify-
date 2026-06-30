from django.contrib.auth.models import AbstractUser
from django.db import models, transaction
from django.utils import timezone

from .managers import CustomUserManager


class CustomUser(AbstractUser):
    username = None
    email = models.EmailField(unique=True)

    PAID = "paid"
    PROMO = "promo"
    SUBSCRIPTION_SOURCES = [
        (PAID, "Paid subscription"),
        (PROMO, "Promo code"),
    ]

    subscription_active = models.BooleanField(default=False)
    subscription_source = models.CharField(
        max_length=10, choices=SUBSCRIPTION_SOURCES, blank=True
    )
    subscription_started_at = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    def __str__(self):
        return self.email

    @property
    def is_subscribed(self):
        return self.subscription_active

    def activate_subscription(self, source):
        """Mark the workspace subscription as active.

        ``source`` is either ``"paid"`` (a checkout completed) or ``"promo"``
        (a valid promo code was redeemed). No payment processor is integrated
        yet; the paid path is the seam where Stripe/Paddle will plug in.
        """
        self.subscription_active = True
        self.subscription_source = source
        self.subscription_started_at = timezone.now()
        self.save(
            update_fields=[
                "subscription_active",
                "subscription_source",
                "subscription_started_at",
            ]
        )


class PromoCode(models.Model):
    """A redeemable code that grants account creation while real payment
    integration is deferred.

    A code is valid when ``is_active`` is True and ``times_used < max_uses``.
    Codes are stored and matched case-insensitively (lowercased on save).
    """

    code = models.CharField(max_length=64, unique=True)
    is_active = models.BooleanField(default=True)
    max_uses = models.PositiveIntegerField(default=1)
    times_used = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return self.code

    def save(self, *args, **kwargs):
        self.code = self.normalize(self.code)
        super().save(*args, **kwargs)

    @staticmethod
    def normalize(code):
        return (code or "").strip().lower()

    @property
    def uses_remaining(self):
        return max(self.max_uses - self.times_used, 0)

    @property
    def is_valid(self):
        return self.is_active and self.times_used < self.max_uses

    @classmethod
    def redeem(cls, raw_code):
        """Atomically consume one use of a valid code.

        Locks the row with ``select_for_update`` and only increments when the
        code is still active and under its cap, so two concurrent sign-ups can
        never push ``times_used`` past ``max_uses``. Returns the PromoCode on
        success, or None if the code is missing, disabled, or exhausted.
        """
        code = cls.normalize(raw_code)
        if not code:
            return None
        with transaction.atomic():
            promo = (
                cls.objects.select_for_update()
                .filter(code=code, is_active=True, times_used__lt=models.F("max_uses"))
                .first()
            )
            if promo is None:
                return None
            promo.times_used = models.F("times_used") + 1
            promo.save(update_fields=["times_used"])
            return promo
