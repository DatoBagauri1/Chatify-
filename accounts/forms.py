from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.db.models import F

from .models import CustomUser, PromoCode

PROMO_ERROR = "Invalid or expired promo code. A valid promo code is required to create an account."


class RegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True, label="Email address")
    # A valid promo code is REQUIRED to create an account.
    promo_code = forms.CharField(
        required=True,
        label="Promo code",
        help_text="A promo code is required to sign up.",
    )

    class Meta:
        model = CustomUser
        fields = ("email", "password1", "password2")

    def clean_promo_code(self):
        code = PromoCode.normalize(self.cleaned_data.get("promo_code"))
        exists = PromoCode.objects.filter(
            code=code, is_active=True, times_used__lt=F("max_uses")
        ).exists()
        if not exists:
            raise forms.ValidationError(PROMO_ERROR)
        return code

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
        return user
