from django.contrib import admin

from .models import Business


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "industry", "created_at")
    list_filter = ("industry",)
    search_fields = ("name", "owner__email")
    ordering = ("-created_at",)
