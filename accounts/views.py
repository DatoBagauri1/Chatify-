from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import redirect_to_login
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import CreateView, TemplateView

from .forms import PROMO_ERROR, RegistrationForm
from .models import CustomUser, PromoCode


class LandingView(TemplateView):
    template_name = "landing.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Illustrative industry showcase copy (exact transcription of the design).
        ctx["industries"] = [
            ("01", "Hospitality", "Take bookings, share the menu, and answer hours questions while you serve.", "0s"),
            ("02", "Retail", "Help shoppers find products, check stock, and track orders day or night.", ".08s"),
            ("03", "Healthcare", "Handle appointment requests and routine patient questions, around the clock.", ".16s"),
            ("04", "Real Estate", "Qualify leads and answer listing questions before you pick up the phone.", ".04s"),
            ("05", "Beauty & Wellness", "Book treatments, explain services, and fill last-minute openings automatically.", ".12s"),
            ("06", "Professional Services", "Screen new client enquiries and route the right ones straight to you.", ".2s"),
        ]
        return ctx


class ProductView(TemplateView):
    template_name = "marketing/product.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Illustrative industry showcase (exact transcription of the design).
        ctx["panels"] = [
            {"key": "hospitality", "biz": "Bella Vista Café",
             "m1": "Hi! Want a table or a look at today's menu?",
             "m2": "A table for 4 tonight?",
             "m3": "Got it — 7pm or 8pm works for four. Which suits you?",
             "kb": "Menu, hours & bookings"},
            {"key": "retail", "biz": "Aria Boutique",
             "m1": "Hi! Looking for something in particular today?",
             "m2": "Is the linen dress in stock?",
             "m3": "Yes — sizes S to L are in. Want me to hold one for you?",
             "kb": "Products, stock & orders"},
            {"key": "healthcare", "biz": "Northside Dental",
             "m1": "Hello! How can we help with your visit today?",
             "m2": "Can I book a check-up?",
             "m3": "Of course — we have Thursday 2pm or Friday 10am. Which works best?",
             "kb": "Services, hours & visits"},
        ]
        return ctx


class PricingView(View):
    """Public pricing page that also drives real subscription activation.

    Anonymous visitors see marketing copy with a "Get Started" CTA to register.
    Authenticated, unsubscribed users get a working checkout button (mocked —
    no payment processor) and a promo-code field. Either path activates the
    $10/month Chatify Pro subscription that gates bot creation.
    """

    template_name = "marketing/pricing.html"

    def get(self, request):
        return render(request, self.template_name, self._context(request))

    def post(self, request):
        if not request.user.is_authenticated:
            return redirect_to_login(self._next(request), login_url=reverse("login"))

        user = request.user
        if user.is_subscribed:
            messages.info(request, _("You're already subscribed."))
            return redirect(self._next(request))

        action = request.POST.get("action")
        if action == "promo":
            code = request.POST.get("promo_code", "").strip()
            if code.lower() == settings.SUBSCRIPTION_PROMO_CODE.lower():
                user.activate_subscription(source=CustomUser.PROMO)
                messages.success(
                    request,
                    _("Promo applied — your first month is free. You can now create bots."),
                )
                return redirect(self._next(request))
            messages.error(request, _("That promo code isn't valid."))
            return render(
                request, self.template_name, self._context(request, promo_error=True)
            )

        # Promo code is the only activation path (no mock-purchase).
        return redirect("pricing")

    def _context(self, request, promo_error=False):
        user = request.user
        return {
            "is_subscribed": user.is_authenticated and user.is_subscribed,
            "promo_error": promo_error,
            "next": self._next(request),
            "price": settings.SUBSCRIPTION_PRICE_USD,
        }

    def _next(self, request):
        nxt = request.POST.get("next") or request.GET.get("next")
        if nxt and url_has_allowed_host_and_scheme(
            nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            return nxt
        return reverse("dashboard")


class DocsView(TemplateView):
    template_name = "marketing/docs.html"


class RegisterView(CreateView):
    form_class = RegistrationForm
    template_name = "accounts/register.html"
    success_url = reverse_lazy("login")

    def form_valid(self, form):
        # A valid promo code is REQUIRED to create an account. Atomically consume
        # the code as the account is created, so two concurrent sign-ups can't
        # push a code past its max_uses. If the last use was claimed between
        # validation and now, redeem() returns None and the whole transaction
        # (including the user) is rolled back.
        with transaction.atomic():
            promo = PromoCode.redeem(form.cleaned_data.get("promo_code"))
            if promo is None:
                form.add_error("promo_code", PROMO_ERROR)
                return self.form_invalid(form)
            response = super().form_valid(form)
            # A valid promo grants access — mark the workspace subscribed so the
            # bot-creation gate is satisfied without re-entering a code.
            self.object.activate_subscription(source=CustomUser.PROMO)
        return response


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "accounts/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        from bots.models import Bot, KnowledgeEntry
        from businesses.models import Business
        from chat.models import Conversation
        user = self.request.user
        bots = Bot.objects.filter(business__owner=user).select_related("business")
        ctx["recent_bots"] = bots[:6]
        ctx["bot_count"] = bots.count()
        ctx["active_count"] = bots.filter(is_active=True).count()
        ctx["conversation_count"] = Conversation.objects.filter(bot__business__owner=user).count()
        ctx["knowledge_count"] = KnowledgeEntry.objects.filter(bot__business__owner=user).count()
        first_biz = Business.objects.filter(owner=user).first()
        ctx["greet_name"] = first_biz.name if first_biz else user.email.split("@")[0]
        return ctx
