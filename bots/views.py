from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from businesses.models import Business

from .models import Bot, KnowledgeEntry


# ── Bot views ──────────────────────────────────────────────────────────────

class BotListView(LoginRequiredMixin, ListView):
    model = Bot
    template_name = "bots/list.html"
    context_object_name = "bots"

    def get_queryset(self):
        return Bot.objects.filter(business__owner=self.request.user).select_related("business")


class BotCreateView(LoginRequiredMixin, CreateView):
    model = Bot
    fields = ["business", "name", "greeting", "fallback_message", "tone"]
    template_name = "bots/form.html"
    success_url = reverse_lazy("bot-list")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["business"].queryset = Business.objects.filter(owner=self.request.user)
        return form

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = "Create Bot"
        ctx["submit_label"] = "Create"
        return ctx


class BotUpdateView(LoginRequiredMixin, UpdateView):
    model = Bot
    fields = ["name", "greeting", "fallback_message", "tone", "is_active"]
    template_name = "bots/form.html"
    success_url = reverse_lazy("bot-list")

    def get_queryset(self):
        return Bot.objects.filter(business__owner=self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = "Edit Bot"
        ctx["submit_label"] = "Save changes"
        ctx["bot"] = self.object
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
        state = "activated" if bot.is_active else "deactivated"
        messages.success(request, f'Bot "{bot.name}" has been {state}.')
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
        ctx["form_title"] = "Add Knowledge Entry"
        ctx["submit_label"] = "Add"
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
        ctx["form_title"] = "Edit Knowledge Entry"
        ctx["submit_label"] = "Save"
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
