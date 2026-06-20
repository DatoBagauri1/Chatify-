from django.shortcuts import get_object_or_404, render
from django.views import View
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from bots.models import Bot
from engine.service import answer

from .models import Conversation, Message
from .serializers import MessageRequestSerializer
from .throttles import BotChatThrottle


class BotPageView(View):
    """GET /b/<slug>/ — public chat page. 404 if bot is missing or inactive."""

    def get(self, request, slug):
        bot = get_object_or_404(Bot, slug=slug, is_active=True)
        return render(request, "chat/bot_page.html", {"bot": bot})


class BotMessageView(APIView):
    """POST /b/<slug>/message/ — receive a visitor message, run the engine, persist & return reply."""

    throttle_classes = [BotChatThrottle]

    def post(self, request, slug):
        bot = get_object_or_404(Bot, slug=slug, is_active=True)

        serializer = MessageRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        session_key = serializer.validated_data["session_key"]
        user_text = serializer.validated_data["message"]

        conv, _ = Conversation.objects.get_or_create(bot=bot, session_key=session_key)

        Message.objects.create(conversation=conv, role="user", text=user_text)

        reply_text, matched_entry, score = answer(bot, user_text)

        Message.objects.create(
            conversation=conv,
            role="bot",
            text=reply_text,
            matched_entry=matched_entry,
            score=score,
        )

        return Response({"reply": reply_text, "score": round(score, 4)})
