import uuid

from django.db import models

from bots.models import Bot, KnowledgeEntry


class Conversation(models.Model):
    bot = models.ForeignKey(Bot, on_delete=models.CASCADE, related_name="conversations")
    session_key = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True)
    started_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Conv {self.session_key} ({self.bot.name})"


class Message(models.Model):
    ROLE_CHOICES = [("user", "User"), ("bot", "Bot")]

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    role = models.CharField(max_length=4, choices=ROLE_CHOICES)
    text = models.TextField()
    matched_entry = models.ForeignKey(
        KnowledgeEntry,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="matched_messages",
    )
    score = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"[{self.role}] {self.text[:60]}"
