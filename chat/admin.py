from django.contrib import admin

from .models import Conversation, Message


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("session_key", "bot", "started_at")
    list_filter = ("bot",)
    ordering = ("-started_at",)
    search_fields = ("session_key",)


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("role", "text_short", "score", "bot_name", "created_at")
    list_filter = ("role", "conversation__bot")
    ordering = ("-created_at",)
    readonly_fields = ("conversation", "matched_entry", "score", "created_at")

    @admin.display(description="Text")
    def text_short(self, obj):
        return obj.text[:80]

    @admin.display(description="Bot")
    def bot_name(self, obj):
        return obj.conversation.bot.name
