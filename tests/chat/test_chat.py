import uuid
import pytest
from unittest.mock import patch
from django.urls import reverse

from chat.models import Conversation, Message


def _post_message(client, slug, message, session_key=None):
    sk = session_key or uuid.uuid4()
    return client.post(
        reverse("bot-message", kwargs={"slug": slug}),
        data={"message": message, "session_key": str(sk)},
        content_type="application/json",
    ), sk


@pytest.mark.django_db
class TestBotPage:
    def test_active_bot_returns_200(self, client, bot_a):
        resp = client.get(reverse("bot-page", kwargs={"slug": bot_a.slug}))
        assert resp.status_code == 200

    def test_inactive_bot_returns_404(self, client, bot_a):
        bot_a.is_active = False
        bot_a.save()
        resp = client.get(reverse("bot-page", kwargs={"slug": bot_a.slug}))
        assert resp.status_code == 404

    def test_unknown_slug_returns_404(self, client):
        resp = client.get("/b/does-not-exist-xyz/")
        assert resp.status_code == 404

    def test_greeting_present_in_page(self, client, bot_a):
        resp = client.get(reverse("bot-page", kwargs={"slug": bot_a.slug}))
        assert bot_a.greeting.encode() in resp.content


@pytest.mark.django_db
class TestBotMessageEndpoint:
    def _engine_patch(self):
        """Patch engine.answer to avoid model download."""
        return patch("chat.views.answer", return_value=("Test reply", None, 0.9))

    def test_returns_reply_and_score(self, client, bot_a):
        with self._engine_patch():
            resp, _ = _post_message(client, bot_a.slug, "hello")
        assert resp.status_code == 200
        data = resp.json()
        assert "reply" in data
        assert "score" in data

    def test_persists_two_messages_per_exchange(self, client, bot_a):
        with self._engine_patch():
            _, sk = _post_message(client, bot_a.slug, "hello")
        assert Message.objects.filter(conversation__session_key=sk).count() == 2

    def test_same_session_key_reuses_conversation(self, client, bot_a):
        sk = uuid.uuid4()
        with self._engine_patch():
            _post_message(client, bot_a.slug, "first", session_key=sk)
            _post_message(client, bot_a.slug, "second", session_key=sk)
        assert Conversation.objects.filter(session_key=sk).count() == 1
        assert Message.objects.filter(conversation__session_key=sk).count() == 4

    def test_different_session_keys_create_different_conversations(self, client, bot_a):
        with self._engine_patch():
            _post_message(client, bot_a.slug, "hi", session_key=uuid.uuid4())
            _post_message(client, bot_a.slug, "hi", session_key=uuid.uuid4())
        assert Conversation.objects.filter(bot=bot_a).count() == 2

    def test_inactive_bot_returns_404(self, client, bot_a):
        bot_a.is_active = False
        bot_a.save()
        resp, _ = _post_message(client, bot_a.slug, "hi")
        assert resp.status_code == 404

    def test_missing_session_key_returns_400(self, client, bot_a):
        resp = client.post(
            reverse("bot-message", kwargs={"slug": bot_a.slug}),
            data={"message": "hi"},
            content_type="application/json",
        )
        assert resp.status_code == 400

    def test_missing_message_returns_400(self, client, bot_a):
        resp = client.post(
            reverse("bot-message", kwargs={"slug": bot_a.slug}),
            data={"session_key": str(uuid.uuid4())},
            content_type="application/json",
        )
        assert resp.status_code == 400

    def test_unknown_slug_returns_404(self, client):
        resp, _ = _post_message(client, "no-such-bot-xyz", "hi")
        assert resp.status_code == 404


@pytest.mark.django_db
class TestThrottling:
    def test_throttle_applied_after_rate_limit(self, client, bot_a, settings):
        # Must reassign the whole dict (not mutate in-place) so Django's
        # setting_changed signal fires and DRF reloads its rate cache.
        settings.REST_FRAMEWORK = {
            **settings.REST_FRAMEWORK,
            "DEFAULT_THROTTLE_RATES": {"chat_message": "2/minute"},
        }
        sk = str(uuid.uuid4())

        with patch("chat.views.answer", return_value=("reply", None, 0.9)):
            for _ in range(2):
                client.post(
                    reverse("bot-message", kwargs={"slug": bot_a.slug}),
                    data={"message": "hi", "session_key": sk},
                    content_type="application/json",
                )
            resp = client.post(
                reverse("bot-message", kwargs={"slug": bot_a.slug}),
                data={"message": "hi", "session_key": sk},
                content_type="application/json",
            )
        assert resp.status_code == 429


# ── Feature 1: dynamic suggestion chips (pure local sampling, no AI) ──────────

@pytest.mark.django_db
class TestSuggestionRefresh:
    def _engine_patch(self):
        return patch("chat.views.answer", return_value=("ok", None, 0.9))

    @staticmethod
    def _pool(bot, questions):
        bot.suggested_questions = questions
        bot.save()

    def test_message_response_includes_suggestions_list(self, client, bot_a):
        self._pool(bot_a, ["Hours?", "Location?", "Refunds?"])
        with self._engine_patch():
            resp, _ = _post_message(client, bot_a.slug, "unrelated question")
        data = resp.json()
        assert "suggestions" in data
        assert isinstance(data["suggestions"], list)
        # all returned chips come from the bot's own pool — no invented text
        assert set(s.lower() for s in data["suggestions"]).issubset(
            {"hours?", "location?", "refunds?"}
        )

    def test_just_asked_question_is_excluded(self, client, bot_a):
        self._pool(bot_a, ["Hours?", "Location?", "Refunds?"])
        with self._engine_patch():
            resp, _ = _post_message(client, bot_a.slug, "hours?")  # case-insensitive
        suggestions = resp.json()["suggestions"]
        assert "hours?" not in [s.lower() for s in suggestions]
        assert len(suggestions) == 2  # the two not-yet-asked questions

    def test_row_hidden_when_too_few_remain(self, client, bot_a):
        self._pool(bot_a, ["Hours?", "Location?"])  # pool of 2
        with self._engine_patch():
            resp, _ = _post_message(client, bot_a.slug, "Hours?")
        # one excluded → only one remains → below the minimum → empty (hide)
        assert resp.json()["suggestions"] == []

    def test_falls_back_to_full_pool_when_everything_asked(self, client, bot_a):
        self._pool(bot_a, ["Hours?", "Location?", "Refunds?"])
        sk = uuid.uuid4()
        with self._engine_patch():
            _post_message(client, bot_a.slug, "Hours?", session_key=sk)
            _post_message(client, bot_a.slug, "Location?", session_key=sk)
            resp, _ = _post_message(client, bot_a.slug, "Refunds?", session_key=sk)
        # all three asked → exclusion empties the pool → fall back to full pool
        assert len(resp.json()["suggestions"]) == 3


# ── Feature 2: embeddable widget — embed route framing & 404 parity ──────────

@pytest.mark.django_db
class TestEmbedRoute:
    def test_active_bot_returns_200(self, client, bot_a):
        resp = client.get(reverse("bot-embed", kwargs={"slug": bot_a.slug}))
        assert resp.status_code == 200

    def test_inactive_bot_returns_404(self, client, bot_a):
        bot_a.is_active = False
        bot_a.save()
        resp = client.get(reverse("bot-embed", kwargs={"slug": bot_a.slug}))
        assert resp.status_code == 404

    def test_unknown_slug_returns_404(self, client):
        resp = client.get("/b/no-such-bot-xyz/embed/")
        assert resp.status_code == 404

    def test_greeting_present(self, client, bot_a):
        resp = client.get(reverse("bot-embed", kwargs={"slug": bot_a.slug}))
        assert bot_a.greeting.encode() in resp.content

    def test_framing_allowed_only_here(self, client, bot_a):
        resp = client.get(reverse("bot-embed", kwargs={"slug": bot_a.slug}))
        # X-Frame-Options dropped (exempt) and framing explicitly allowed
        assert "X-Frame-Options" not in resp
        assert resp["Content-Security-Policy"] == "frame-ancestors *"

    def test_hosted_page_keeps_frame_protection(self, client, bot_a):
        resp = client.get(reverse("bot-page", kwargs={"slug": bot_a.slug}))
        assert resp["X-Frame-Options"] == "DENY"
        assert "Content-Security-Policy" not in resp


# ── Feature 2: CORS scoped to the message endpoint only ──────────────────────

@pytest.mark.django_db
class TestMessageCors:
    def test_post_response_has_cors_header(self, client, bot_a):
        with patch("chat.views.answer", return_value=("ok", None, 0.9)):
            resp, _ = _post_message(client, bot_a.slug, "hi")
        assert resp["Access-Control-Allow-Origin"] == "*"

    def test_preflight_options_allowed(self, client, bot_a):
        resp = client.options(
            reverse("bot-message", kwargs={"slug": bot_a.slug}),
            content_type="application/json",
        )
        assert resp.status_code == 200
        assert resp["Access-Control-Allow-Origin"] == "*"
        assert "POST" in resp["Access-Control-Allow-Methods"]

    def test_hosted_page_has_no_cors(self, client, bot_a):
        resp = client.get(reverse("bot-page", kwargs={"slug": bot_a.slug}))
        assert "Access-Control-Allow-Origin" not in resp

    def test_embed_page_has_no_cors(self, client, bot_a):
        resp = client.get(reverse("bot-embed", kwargs={"slug": bot_a.slug}))
        assert "Access-Control-Allow-Origin" not in resp

    def test_dashboard_has_no_cors(self, client, user_a):
        client.force_login(user_a)
        resp = client.get(reverse("bot-list"))
        assert "Access-Control-Allow-Origin" not in resp
