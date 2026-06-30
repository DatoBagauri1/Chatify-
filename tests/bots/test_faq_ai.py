from unittest.mock import MagicMock, patch

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from bots.faq_ai import (
    FaqGenerationError,
    _coerce_suggestions,
    _parse_pairs,
    _parse_response,
    generate_faqs,
)
from bots.models import KnowledgeEntry


@pytest.fixture(autouse=True)
def clear_cache():
    """Reset cooldown + throttle state (LocMemCache is process-global)."""
    from django.core.cache import cache
    cache.clear()
    yield
    cache.clear()


# ── Defensive parsing (no DB, no network) ────────────────────────────────────

class TestParsePairs:
    def test_plain_json_array(self):
        out = _parse_pairs('[{"question":"Q1","answer":"A1"},{"question":"Q2","answer":"A2"}]')
        assert out == [
            {"question": "Q1", "answer": "A1"},
            {"question": "Q2", "answer": "A2"},
        ]

    def test_markdown_fenced_json(self):
        text = '```json\n[{"question":"Q","answer":"A"}]\n```'
        assert _parse_pairs(text) == [{"question": "Q", "answer": "A"}]

    def test_plain_fence_without_lang(self):
        text = '```\n[{"question":"Q","answer":"A"}]\n```'
        assert _parse_pairs(text) == [{"question": "Q", "answer": "A"}]

    def test_json_wrapped_in_prose(self):
        text = 'Sure! Here are your FAQs:\n[{"question":"Q","answer":"A"}]\nHope this helps.'
        assert _parse_pairs(text) == [{"question": "Q", "answer": "A"}]

    def test_garbage_returns_empty(self):
        assert _parse_pairs("I cannot help with that.") == []
        assert _parse_pairs("") == []
        assert _parse_pairs(None) == []

    def test_non_list_json_returns_empty(self):
        assert _parse_pairs('{"question":"Q","answer":"A"}') == []

    def test_skips_items_missing_fields(self):
        text = '[{"question":"Q","answer":"A"},{"question":"","answer":"A"},{"question":"Q2"}]'
        assert _parse_pairs(text) == [{"question": "Q", "answer": "A"}]

    def test_truncates_overlong_question(self):
        long_q = "x" * 600
        out = _parse_pairs('[{"question":"' + long_q + '","answer":"A"}]')
        assert len(out[0]["question"]) == 500

    def test_caps_number_of_pairs(self):
        items = ",".join('{"question":"Q%d","answer":"A"}' % i for i in range(40))
        out = _parse_pairs("[" + items + "]")
        assert len(out) == 25


# ── Service layer (Gemini mocked — never hits the real API) ───────────────────

class TestGenerateFaqs:
    def test_missing_api_key_raises_config_error(self, settings):
        settings.GEMINI_API_KEY = ""
        with pytest.raises(FaqGenerationError):
            generate_faqs("A detailed enough business description goes here.")

    def test_success_returns_faqs_and_suggestions(self, settings):
        settings.GEMINI_API_KEY = "test-key"
        fake_resp = MagicMock()
        fake_resp.text = ('{"faqs":[{"question":"Hours?","answer":"9-5"}],'
                          '"suggested_questions":["When are you open?","Do you ship?"]}')
        fake_client = MagicMock()
        fake_client.models.generate_content.return_value = fake_resp
        with patch("google.genai.Client", return_value=fake_client):
            result = generate_faqs("We are a shop open weekdays nine to five.")
        assert result["faqs"] == [{"question": "Hours?", "answer": "9-5"}]
        assert result["suggested_questions"] == ["When are you open?", "Do you ship?"]

    def test_industry_is_woven_into_prompt(self, settings):
        settings.GEMINI_API_KEY = "test-key"
        fake_resp = MagicMock()
        fake_resp.text = '{"faqs":[{"question":"Q","answer":"A"}],"suggested_questions":[]}'
        fake_client = MagicMock()
        fake_client.models.generate_content.return_value = fake_resp
        with patch("google.genai.Client", return_value=fake_client):
            generate_faqs("A small neighbourhood business.", business_type="Hospitality")
        sent = fake_client.models.generate_content.call_args.kwargs["contents"]
        assert "Hospitality" in sent

    def test_network_error_raises_friendly_error(self, settings):
        settings.GEMINI_API_KEY = "test-key"
        with patch("google.genai.Client", side_effect=RuntimeError("boom")):
            with pytest.raises(FaqGenerationError):
                generate_faqs("We are a shop open weekdays nine to five.")

    def test_unparseable_response_raises(self, settings):
        settings.GEMINI_API_KEY = "test-key"
        fake_resp = MagicMock()
        fake_resp.text = "Sorry, I can't do that."
        fake_client = MagicMock()
        fake_client.models.generate_content.return_value = fake_resp
        with patch("google.genai.Client", return_value=fake_client):
            with pytest.raises(FaqGenerationError):
                generate_faqs("We are a shop open weekdays nine to five.")


# ── Generation endpoint (owner-scoped, throttled, saves nothing) ──────────────

DESC = "Northwind Coffee is a roaster and cafe open weekdays, shipping nationwide."
PAIRS = [{"question": "Are you open weekends?", "answer": "Yes, 8am-4pm."}]
SUGG = ["Are you open weekends?", "Do you ship nationwide?", "Where are you?"]
RESULT = {"faqs": PAIRS, "suggested_questions": SUGG}


@pytest.mark.django_db
class TestFaqGenerateView:
    def test_owner_can_generate_and_nothing_is_saved(self, user_a, bot_a):
        api = APIClient()
        api.force_authenticate(user_a)
        with patch("bots.views.generate_faqs", return_value=RESULT) as gen:
            resp = api.post(
                reverse("faq-generate", kwargs={"bot_pk": bot_a.pk}),
                {"description": DESC}, format="json",
            )
        assert resp.status_code == 200
        assert resp.json()["faqs"] == PAIRS
        assert resp.json()["suggested_questions"] == SUGG
        gen.assert_called_once()
        # Review-before-save: generation must persist nothing.
        assert KnowledgeEntry.objects.filter(bot=bot_a).count() == 0
        bot_a.refresh_from_db()
        assert bot_a.suggested_questions == []  # not saved until approval

    def test_other_owner_cannot_generate_for_someone_elses_bot(self, user_b, bot_a):
        api = APIClient()
        api.force_authenticate(user_b)
        with patch("bots.views.generate_faqs", return_value=RESULT):
            resp = api.post(
                reverse("faq-generate", kwargs={"bot_pk": bot_a.pk}),
                {"description": DESC}, format="json",
            )
        assert resp.status_code == 404

    def test_anonymous_is_rejected(self, bot_a):
        resp = APIClient().post(
            reverse("faq-generate", kwargs={"bot_pk": bot_a.pk}),
            {"description": DESC}, format="json",
        )
        assert resp.status_code in (401, 403)

    def test_short_description_rejected(self, user_a, bot_a):
        api = APIClient()
        api.force_authenticate(user_a)
        resp = api.post(
            reverse("faq-generate", kwargs={"bot_pk": bot_a.pk}),
            {"description": "too short"}, format="json",
        )
        assert resp.status_code == 400

    def test_generation_error_returns_clear_message(self, user_a, bot_a):
        api = APIClient()
        api.force_authenticate(user_a)
        with patch("bots.views.generate_faqs", side_effect=FaqGenerationError("AI is down")):
            resp = api.post(
                reverse("faq-generate", kwargs={"bot_pk": bot_a.pk}),
                {"description": DESC}, format="json",
            )
        assert resp.status_code == 502
        assert "AI is down" in resp.json()["error"]

    def test_per_business_cooldown_blocks_rapid_second_call(self, user_a, bot_a):
        api = APIClient()
        api.force_authenticate(user_a)
        with patch("bots.views.generate_faqs", return_value=RESULT):
            first = api.post(
                reverse("faq-generate", kwargs={"bot_pk": bot_a.pk}),
                {"description": DESC}, format="json",
            )
            second = api.post(
                reverse("faq-generate", kwargs={"bot_pk": bot_a.pk}),
                {"description": DESC}, format="json",
            )
        assert first.status_code == 200
        assert second.status_code == 429


# ── Save endpoint (explicit approval → real entries → re-embed signal) ────────

@pytest.mark.django_db
class TestFaqSaveView:
    def test_approved_pairs_are_saved_as_entries(self, client, user_a, bot_a, settings):
        settings.BOT_ENGINE = "tfidf"  # avoid model download in the signal
        client.force_login(user_a)
        resp = client.post(
            reverse("faq-save", kwargs={"bot_pk": bot_a.pk}),
            {"question": ["Q1", "Q2"], "answer": ["A1", "A2"]},
        )
        assert resp.status_code == 302
        entries = KnowledgeEntry.objects.filter(bot=bot_a).order_by("question")
        assert list(entries.values_list("question", "answer")) == [("Q1", "A1"), ("Q2", "A2")]

    def test_blank_pairs_are_skipped(self, client, user_a, bot_a, settings):
        settings.BOT_ENGINE = "tfidf"
        client.force_login(user_a)
        client.post(
            reverse("faq-save", kwargs={"bot_pk": bot_a.pk}),
            {"question": ["Good", "", "  "], "answer": ["Answer", "x", ""]},
        )
        assert KnowledgeEntry.objects.filter(bot=bot_a).count() == 1

    def test_other_owner_cannot_save_to_foreign_bot(self, client, user_b, bot_a):
        client.force_login(user_b)
        resp = client.post(
            reverse("faq-save", kwargs={"bot_pk": bot_a.pk}),
            {"question": ["Q"], "answer": ["A"]},
        )
        assert resp.status_code == 404
        assert KnowledgeEntry.objects.filter(bot=bot_a).count() == 0

    def test_saving_triggers_reembed_signal(self, client, user_a, bot_a, settings):
        settings.BOT_ENGINE = "tfidf"
        client.force_login(user_a)
        with patch("engine.service.invalidate_tfidf_cache") as reembed:
            client.post(
                reverse("faq-save", kwargs={"bot_pk": bot_a.pk}),
                {"question": ["Q1"], "answer": ["A1"]},
            )
        reembed.assert_called_with(bot_a.id)

    def test_approved_suggestions_saved_to_bot(self, client, user_a, bot_a, settings):
        settings.BOT_ENGINE = "tfidf"
        client.force_login(user_a)
        client.post(
            reverse("faq-save", kwargs={"bot_pk": bot_a.pk}),
            {"question": ["Q1"], "answer": ["A1"],
             "suggested": ["When are you open?", "  ", "Do you ship?"]},
        )
        bot_a.refresh_from_db()
        assert bot_a.suggested_questions == ["When are you open?", "Do you ship?"]

    def test_save_without_suggested_field_does_not_wipe(self, client, user_a, bot_a, settings):
        settings.BOT_ENGINE = "tfidf"
        bot_a.suggested_questions = ["keep me"]
        bot_a.save()
        client.force_login(user_a)
        client.post(
            reverse("faq-save", kwargs={"bot_pk": bot_a.pk}),
            {"question": ["Q1"], "answer": ["A1"]},  # no 'suggested' field
        )
        bot_a.refresh_from_db()
        assert bot_a.suggested_questions == ["keep me"]


# ── New-shape parsing: faqs + suggested_questions ─────────────────────────────

class TestParseResponse:
    def test_object_shape_returns_both(self):
        text = ('{"faqs":[{"question":"Q","answer":"A"}],'
                '"suggested_questions":["s1","s2","s3"]}')
        out = _parse_response(text)
        assert out["faqs"] == [{"question": "Q", "answer": "A"}]
        assert out["suggested_questions"] == ["s1", "s2", "s3"]

    def test_markdown_fenced_object(self):
        text = '```json\n{"faqs":[{"question":"Q","answer":"A"}],"suggested_questions":["s1"]}\n```'
        out = _parse_response(text)
        assert out["faqs"] == [{"question": "Q", "answer": "A"}]
        assert out["suggested_questions"] == ["s1"]

    def test_bare_array_is_backward_compatible(self):
        out = _parse_response('[{"question":"Q","answer":"A"}]')
        assert out["faqs"] == [{"question": "Q", "answer": "A"}]
        assert out["suggested_questions"] == []

    def test_garbage_returns_empty_both(self):
        out = _parse_response("nope")
        assert out == {"faqs": [], "suggested_questions": []}

    def test_suggestions_capped_stripped_and_filtered(self):
        assert _coerce_suggestions(["  a  ", "", "b", "c", "d"]) == ["a", "b", "c"]

    def test_suggestions_tolerate_dict_items(self):
        assert _coerce_suggestions([{"question": "hi"}, "there"]) == ["hi", "there"]

    def test_suggestions_non_list_is_empty(self):
        assert _coerce_suggestions("not a list") == []


# ── Public chat chips render from real data ───────────────────────────────────

@pytest.mark.django_db
class TestPublicChips:
    def test_chips_render_from_bot_suggested_questions(self, client, bot_a):
        bot_a.suggested_questions = ["What are your hours?", "Do you ship?"]
        bot_a.save()
        html = client.get(reverse("bot-page", kwargs={"slug": bot_a.slug})).content.decode()
        assert 'id="chat-chips"' in html
        assert "What are your hours?" in html
        assert "Do you ship?" in html

    def test_no_chip_row_when_empty(self, client, bot_a):
        bot_a.suggested_questions = []
        bot_a.save()
        html = client.get(reverse("bot-page", kwargs={"slug": bot_a.slug})).content.decode()
        assert 'id="chat-chips"' not in html

    def test_chips_fall_back_to_knowledge_questions(self, client, bot_a):
        bot_a.suggested_questions = []  # no AI suggestions
        bot_a.save()
        KnowledgeEntry.objects.bulk_create([
            KnowledgeEntry(bot=bot_a, question="Where are you located?", answer="."),
            KnowledgeEntry(bot=bot_a, question="Do you offer refunds?", answer="."),
        ])
        html = client.get(reverse("bot-page", kwargs={"slug": bot_a.slug})).content.decode()
        assert 'id="chat-chips"' in html
        assert "Where are you located?" in html
        assert "Do you offer refunds?" in html

    def test_chips_combine_suggestions_then_knowledge_deduped(self, client, bot_a):
        bot_a.suggested_questions = ["What are your hours?"]
        bot_a.save()
        KnowledgeEntry.objects.bulk_create([
            KnowledgeEntry(bot=bot_a, question="what are your HOURS?", answer="."),  # dup
            KnowledgeEntry(bot=bot_a, question="Do you ship?", answer="."),
        ])
        html = client.get(reverse("bot-page", kwargs={"slug": bot_a.slug})).content.decode()
        assert html.count('class="chat-chip"') == 2  # hours (once) + ship
        assert "Do you ship?" in html

    def test_chips_capped_at_six(self, client, bot_a):
        bot_a.suggested_questions = []
        bot_a.save()
        KnowledgeEntry.objects.bulk_create([
            KnowledgeEntry(bot=bot_a, question=f"Question {i}?", answer=".") for i in range(10)
        ])
        html = client.get(reverse("bot-page", kwargs={"slug": bot_a.slug})).content.decode()
        assert html.count('class="chat-chip"') == 6


# ── Fallback contact info (pure string logic, no external calls) ──────────────

@pytest.mark.django_db
class TestFallbackContact:
    def test_appends_phone_when_set(self, bot_a):
        bot_a.fallback_message = "Sorry, I'm not sure about that."
        bot_a.contact_phone = "+1 555-0100"
        bot_a.save()
        assert bot_a.fallback_with_contact() == (
            "Sorry, I'm not sure about that. "
            "You can also reach our team directly at +1 555-0100."
        )

    def test_plain_when_no_phone(self, bot_a):
        bot_a.fallback_message = "Sorry, I'm not sure about that."
        bot_a.contact_phone = ""
        bot_a.save()
        assert bot_a.fallback_with_contact() == "Sorry, I'm not sure about that."

    def test_engine_fallback_includes_phone(self, bot_a, settings):
        settings.BOT_ENGINE = "tfidf"
        bot_a.fallback_message = "No answer for that."
        bot_a.contact_phone = "+1 555-0100"
        bot_a.save()
        from engine.service import answer, invalidate_tfidf_cache
        invalidate_tfidf_cache(bot_a.pk)
        reply, entry, score = answer(bot_a, "an utterly unrelated question")
        assert entry is None
        assert reply.endswith("reach our team directly at +1 555-0100.")
