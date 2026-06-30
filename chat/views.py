from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, render
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.clickjacking import xframe_options_exempt
from django.views.generic import ListView
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from bots.models import Bot
from engine.service import answer

from .models import Conversation, Message
from .serializers import MessageRequestSerializer
from .suggestions import initial_chips, sample_chips
from .throttles import BotChatThrottle


class BotPageView(View):
    """GET /b/<slug>/ — public chat page. 404 if bot is missing or inactive."""

    def get(self, request, slug):
        bot = get_object_or_404(Bot, slug=slug, is_active=True)
        # Tappable suggestion chips, all from already-stored data — NO AI call.
        return render(
            request,
            "chat/bot_page.html",
            {"bot": bot, "chips": initial_chips(bot)},
        )


@method_decorator(xframe_options_exempt, name="dispatch")
class BotEmbedView(View):
    """GET /b/<slug>/embed/ — stripped-down chat for framing on a customer's
    own website. Same engine and 404 behaviour as the hosted page, but no app
    chrome and explicitly framable from any origin.

    Framing exemption is scoped to THIS view only:
    - ``xframe_options_exempt`` drops the site-wide ``X-Frame-Options`` header
      that the clickjacking middleware would otherwise add.
    - an explicit ``frame-ancestors *`` CSP allows embedding anywhere, even if
      a site-wide CSP is introduced later. Every other route keeps its default
      clickjacking protection.
    """

    def get(self, request, slug):
        bot = get_object_or_404(Bot, slug=slug, is_active=True)
        response = render(
            request,
            "chat/bot_embed.html",
            {"bot": bot, "chips": initial_chips(bot)},
        )
        response["Content-Security-Policy"] = "frame-ancestors *"
        return response


class BotMessageView(APIView):
    """POST /b/<slug>/message/ — receive a visitor message, run the engine,
    persist, and return the reply plus a freshly-sampled suggestion set.

    Cross-origin (CORS) is opened permissively on THIS endpoint only, so the
    embeddable widget can talk to it from any business domain — mirroring how
    the hosted chat page is already public. No other route is affected.
    """

    throttle_classes = [BotChatThrottle]

    def get_throttles(self):
        # CORS preflight (OPTIONS) must not consume a visitor's message quota.
        if self.request.method == "OPTIONS":
            return []
        return super().get_throttles()

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Access-Control-Allow-Origin"] = "*"
        response["Access-Control-Allow-Methods"] = "POST, OPTIONS"
        response["Access-Control-Allow-Headers"] = "Content-Type"
        response["Access-Control-Max-Age"] = "86400"
        return response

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

        # Refresh chips from local data only, excluding everything this session
        # has already asked (the just-sent message included, since it was
        # persisted above). Pure sampling — no AI call.
        asked_lower = {
            (text or "").strip().lower()
            for text in Message.objects.filter(
                conversation=conv, role="user"
            ).values_list("text", flat=True)
        }

        return Response({
            "reply": reply_text,
            "score": round(score, 4),
            "suggestions": sample_chips(bot, asked_lower),
        })


class ConversationListView(LoginRequiredMixin, ListView):
    """Authenticated view: all conversations for the current user's bots, newest first."""

    template_name = "chat/conversation_list.html"
    context_object_name = "conversations"

    def get_queryset(self):
        return (
            Conversation.objects
            .filter(bot__business__owner=self.request.user)
            .select_related("bot", "bot__business")
            .prefetch_related("messages")
            .order_by("-started_at")
        )
