from django.contrib.auth.forms import UserCreationForm
from django import forms

from .models import CustomUser


class RegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True, label="Email address")

    class Meta:
        model = CustomUser
        fields = ("email", "password1", "password2")

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
        return user
