from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser, PromoCode


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ("code", "is_active", "max_uses", "times_used", "uses_remaining", "created_at")
    list_filter = ("is_active",)
    search_fields = ("code",)
    readonly_fields = ("times_used", "created_at")

    @admin.display(description="Uses remaining")
    def uses_remaining(self, obj):
        return obj.uses_remaining


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    model = CustomUser
    list_display = ("email", "subscription_active", "subscription_source", "is_staff", "is_active", "date_joined")
    list_filter = ("subscription_active", "subscription_source", "is_staff", "is_active")
    ordering = ("-date_joined",)
    search_fields = ("email",)

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Subscription", {"fields": ("subscription_active", "subscription_source", "subscription_started_at")}),
        ("Permissions", {"fields": ("is_staff", "is_active", "is_superuser", "groups", "user_permissions")}),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "password1", "password2", "is_staff", "is_active"),
        }),
    )
