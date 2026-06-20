from django.contrib import admin

from .models import Bot, KnowledgeEntry


@admin.register(Bot)
class BotAdmin(admin.ModelAdmin):
    list_display = ("name", "business", "slug", "is_active", "tone", "created_at")
    list_filter = ("is_active", "tone")
    search_fields = ("name", "slug", "business__name")
    ordering = ("-created_at",)
    readonly_fields = ("slug", "created_at")


@admin.register(KnowledgeEntry)
class KnowledgeEntryAdmin(admin.ModelAdmin):
    list_display = ("question_short", "bot", "has_embedding", "updated_at")
    list_filter = ("bot",)
    search_fields = ("question", "answer")
    ordering = ("-updated_at",)
    readonly_fields = ("embedding", "updated_at")

    @admin.display(description="Question")
    def question_short(self, obj):
        return obj.question[:80]

    @admin.display(boolean=True, description="Embedded")
    def has_embedding(self, obj):
        return obj.embedding is not None
