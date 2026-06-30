from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.cache import cache
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from businesses.models import Business

from .faq_ai import FaqGenerationError, generate_faqs
from .models import Bot, KnowledgeEntry


class SubscriptionRequiredMixin:
    """Require an active Chatify Pro subscription before the view runs.

    Stacks below LoginRequiredMixin (which handles anonymous users first), so
    by the time this runs the user is authenticated. Unsubscribed users are
    sent to the pricing page to buy or redeem a promo code, preserving where
    they were headed via ``next``.
    """

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.is_subscribed:
            messages.info(
                request,
                _("An active subscription is required to create a bot. "
                  "Subscribe or enter a promo code to continue."),
            )
            url = reverse("pricing") + "?" + urlencode({"next": request.get_full_path()})
            return redirect(url)
        return super().dispatch(request, *args, **kwargs)


# ── Bot views ──────────────────────────────────────────────────────────────

class BotListView(LoginRequiredMixin, ListView):
    model = Bot
    template_name = "bots/list.html"
    context_object_name = "bots"

    def get_queryset(self):
        return Bot.objects.filter(business__owner=self.request.user).select_related("business")


class BotCreateView(LoginRequiredMixin, SubscriptionRequiredMixin, CreateView):
    model = Bot
    fields = ["business", "name", "greeting", "fallback_message", "contact_phone", "tone"]
    template_name = "bots/form.html"
    success_url = reverse_lazy("bot-list")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["business"].queryset = Business.objects.filter(owner=self.request.user)
        return form

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = _("Create Bot")
        ctx["submit_label"] = _("Create")
        return ctx


class BotUpdateView(LoginRequiredMixin, UpdateView):
    model = Bot
    fields = ["name", "greeting", "fallback_message", "contact_phone", "tone", "is_active"]
    template_name = "bots/form.html"
    success_url = reverse_lazy("bot-list")

    def get_queryset(self):
        return Bot.objects.filter(business__owner=self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = _("Edit Bot")
        ctx["submit_label"] = _("Save changes")
        ctx["bot"] = self.object
        # Source of truth for the embed snippet's domain: the env-configured
        # SITE_URL in production, falling back to the request host in dev.
        # Never a hardcoded localhost — the snippet reflects wherever the app runs.
        ctx["embed_origin"] = settings.SITE_URL or self.request.build_absolute_uri("/").rstrip("/")
        return ctx


class BotDeleteView(LoginRequiredMixin, DeleteView):
    model = Bot
    template_name = "bots/confirm_delete.html"
    success_url = reverse_lazy("bot-list")

    def get_queryset(self):
        return Bot.objects.filter(business__owner=self.request.user)


class BotActivateView(LoginRequiredMixin, View):
    """Toggle bot is_active flag. Seam for future payment integration."""

    def post(self, request, pk):
        bot = get_object_or_404(Bot, pk=pk, business__owner=request.user)
        # TODO: payment integration (Stripe/Paddle) gates this in production.
        bot.is_active = not bot.is_active
        bot.save(update_fields=["is_active"])
        if bot.is_active:
            msg = _('Bot "%(name)s" has been activated.') % {"name": bot.name}
        else:
            msg = _('Bot "%(name)s" has been deactivated.') % {"name": bot.name}
        messages.success(request, msg)
        return redirect("bot-list")


# ── KnowledgeEntry views ───────────────────────────────────────────────────

def _get_bot_for_owner(request, bot_pk):
    return get_object_or_404(Bot, pk=bot_pk, business__owner=request.user)


class KnowledgeListView(LoginRequiredMixin, ListView):
    model = KnowledgeEntry
    template_name = "bots/knowledge_list.html"
    context_object_name = "entries"

    def get_queryset(self):
        self.bot = _get_bot_for_owner(self.request, self.kwargs["bot_pk"])
        return KnowledgeEntry.objects.filter(bot=self.bot)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["bot"] = self.bot
        return ctx


class KnowledgeCreateView(LoginRequiredMixin, CreateView):
    model = KnowledgeEntry
    fields = ["question", "answer"]
    template_name = "bots/knowledge_form.html"

    def dispatch(self, request, *args, **kwargs):
        self.bot = _get_bot_for_owner(request, kwargs["bot_pk"])
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.bot = self.bot
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy("knowledge-list", kwargs={"bot_pk": self.bot.pk})

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["bot"] = self.bot
        ctx["form_title"] = _("Add Knowledge Entry")
        ctx["submit_label"] = _("Add")
        return ctx


class KnowledgeUpdateView(LoginRequiredMixin, UpdateView):
    model = KnowledgeEntry
    fields = ["question", "answer"]
    template_name = "bots/knowledge_form.html"

    def get_queryset(self):
        self.bot = _get_bot_for_owner(self.request, self.kwargs["bot_pk"])
        return KnowledgeEntry.objects.filter(bot=self.bot)

    def get_success_url(self):
        return reverse_lazy("knowledge-list", kwargs={"bot_pk": self.bot.pk})

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["bot"] = self.bot
        ctx["form_title"] = _("Edit Knowledge Entry")
        ctx["submit_label"] = _("Save")
        return ctx


class KnowledgeDeleteView(LoginRequiredMixin, DeleteView):
    model = KnowledgeEntry
    template_name = "bots/knowledge_confirm_delete.html"

    def get_queryset(self):
        self.bot = _get_bot_for_owner(self.request, self.kwargs["bot_pk"])
        return KnowledgeEntry.objects.filter(bot=self.bot)

    def get_success_url(self):
        return reverse_lazy("knowledge-list", kwargs={"bot_pk": self.bot.pk})

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["bot"] = self.bot
        return ctx


class KnowledgeBulkAddView(LoginRequiredMixin, View):
    """Quick-add multiple FAQ entries from a textarea (Q: ...\nA: ... blocks)."""

    template_name = "bots/knowledge_bulk_add.html"

    def get(self, request, bot_pk):
        bot = _get_bot_for_owner(request, bot_pk)
        return self._render(request, bot)

    def post(self, request, bot_pk):
        bot = _get_bot_for_owner(request, bot_pk)
        raw = request.POST.get("entries", "").strip()
        entries = self._parse(raw)
        if not entries:
            messages.error(request, "No valid Q/A pairs found. Use 'Q: ...' then 'A: ...' format.")
            return self._render(request, bot, raw)

        KnowledgeEntry.objects.bulk_create(
            [KnowledgeEntry(bot=bot, question=q, answer=a) for q, a in entries]
        )
        messages.success(request, f"Added {len(entries)} knowledge entries.")
        return redirect("knowledge-list", bot_pk=bot.pk)

    def _render(self, request, bot, raw=""):
        from django.shortcuts import render
        return render(request, self.template_name, {"bot": bot, "raw": raw})

    @staticmethod
    def _parse(text):
        pairs = []
        current_q = current_a = None
        for line in text.splitlines():
            line = line.strip()
            if line.lower().startswith("q:"):
                if current_q and current_a:
                    pairs.append((current_q, current_a))
                current_q = line[2:].strip()
                current_a = None
            elif line.lower().startswith("a:") and current_q:
                current_a = line[2:].strip()
        if current_q and current_a:
            pairs.append((current_q, current_a))
        return pairs


# ── AI FAQ generation (onboarding only — never on the chat path) ─────────────

class FaqGenerateThrottle(ScopedRateThrottle):
    """Platform-wide guard on the shared Gemini key, per authenticated owner."""

    scope = "faq_generate"


class FaqGenerateView(APIView):
    """POST /bots/<bot_pk>/knowledge/generate/

    Owner-only. Sends the business description to Gemini and returns drafted
    Q&A pairs as JSON for in-page review. Persists NOTHING — the owner must
    approve via FaqSaveView. Protected by a per-owner DRF throttle and a
    per-business cooldown so one business can't drain the shared free quota.
    """

    permission_classes = [IsAuthenticated]
    throttle_classes = [FaqGenerateThrottle]
    throttle_scope = "faq_generate"

    def post(self, request, bot_pk):
        bot = get_object_or_404(Bot, pk=bot_pk, business__owner=request.user)

        description = (request.data.get("description") or "").strip()
        if len(description) < 20:
            return Response(
                {"error": "Please describe your business in a bit more detail first "
                          "(at least a sentence or two)."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        cooldown = getattr(settings, "FAQ_GENERATION_COOLDOWN", 120)
        cooldown_key = f"faq_cooldown:{bot.business_id}"
        if cache.get(cooldown_key):
            return Response(
                {"error": "You just generated FAQs for this business. "
                          "Please wait a couple of minutes before generating again."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        # Tailor generation to the business's saved industry (skip the generic
        # "Other"). No extra input needed from the owner.
        biz = bot.business
        industry = "" if biz.industry == "other" else biz.get_industry_display()
        try:
            result = generate_faqs(description, business_type=industry)
        except FaqGenerationError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        # Only start the cooldown after a successful call.
        cache.set(cooldown_key, True, timeout=cooldown)
        return Response({
            "faqs": result["faqs"],
            "suggested_questions": result["suggested_questions"],
        })


class FaqSaveView(LoginRequiredMixin, View):
    """POST /bots/<bot_pk>/knowledge/save-generated/

    Persists the owner-approved pairs. Creates each KnowledgeEntry with
    .create() (not bulk_create) so the existing post_save re-embedding signal
    fires per entry — making these identical to manually-added entries.
    """

    def post(self, request, bot_pk):
        bot = _get_bot_for_owner(request, bot_pk)
        questions = request.POST.getlist("question")
        answers = request.POST.getlist("answer")

        created = 0
        for question, answer in zip(questions, answers):
            question, answer = question.strip(), answer.strip()
            if question and answer:
                KnowledgeEntry.objects.create(
                    bot=bot, question=question[:500], answer=answer
                )
                created += 1

        # Approved suggested questions → bot.suggested_questions (chips on the
        # public page). Only touch the field if the form actually carried it,
        # so saving FAQs alone never wipes existing chips.
        suggested_saved = 0
        if "suggested" in request.POST:
            suggested = [s.strip() for s in request.POST.getlist("suggested") if s.strip()][:3]
            bot.suggested_questions = suggested
            bot.save(update_fields=["suggested_questions"])
            suggested_saved = len(suggested)

        if created or suggested_saved:
            parts = []
            if created:
                parts.append(f"{created} FAQ{'' if created == 1 else 's'}")
            if suggested_saved:
                parts.append(f"{suggested_saved} suggested question{'' if suggested_saved == 1 else 's'}")
            messages.success(
                request,
                "Saved " + " and ".join(parts) + ". "
                "They're now live like any other entry.",
            )
        else:
            messages.error(request, "Nothing was approved, so nothing was saved.")
        return redirect("knowledge-list", bot_pk=bot.pk)
