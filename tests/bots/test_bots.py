import pytest
from django.urls import reverse

from bots.models import Bot, KnowledgeEntry
from businesses.models import Business


@pytest.mark.django_db
class TestBotOwnerScoping:
    def test_user_only_sees_own_bots(self, client, user_a, user_b, bot_a, bot_b):
        client.force_login(user_a)
        resp = client.get(reverse("bot-list"))
        assert resp.status_code == 200
        qs = resp.context["bots"]
        assert bot_a in qs
        assert bot_b not in qs

    def test_user_b_cannot_edit_user_a_bot(self, client, user_b, bot_a):
        client.force_login(user_b)
        resp = client.get(reverse("bot-update", kwargs={"pk": bot_a.pk}))
        assert resp.status_code == 404

    def test_user_b_cannot_delete_user_a_bot(self, client, user_b, bot_a):
        client.force_login(user_b)
        resp = client.post(reverse("bot-delete", kwargs={"pk": bot_a.pk}))
        assert resp.status_code == 404

    def test_user_b_cannot_view_user_a_knowledge(self, client, user_b, bot_a):
        client.force_login(user_b)
        resp = client.get(reverse("knowledge-list", kwargs={"bot_pk": bot_a.pk}))
        assert resp.status_code == 404


@pytest.mark.django_db
class TestSlugGeneration:
    def test_slug_auto_generated_from_name(self, db, business_a):
        bot = Bot.objects.create(business=business_a, name="My Cool Bot")
        assert bot.slug == "my-cool-bot"

    def test_slug_collision_resolved_with_suffix(self, db, business_a):
        bot1 = Bot.objects.create(business=business_a, name="Bot")
        bot2 = Bot.objects.create(business=business_a, name="Bot")
        assert bot1.slug == "bot"
        assert bot2.slug == "bot-1"

    def test_slug_not_overwritten_if_already_set(self, db, business_a):
        bot = Bot.objects.create(business=business_a, name="Bot", slug="custom-slug")
        assert bot.slug == "custom-slug"


@pytest.mark.django_db
class TestKnowledgeEntryOwnerScoping:
    def test_user_b_cannot_edit_user_a_entry(self, client, user_b, bot_a, knowledge_entry):
        client.force_login(user_b)
        resp = client.get(reverse("knowledge-update", kwargs={"bot_pk": bot_a.pk, "pk": knowledge_entry.pk}))
        assert resp.status_code == 404

    def test_user_b_cannot_delete_user_a_entry(self, client, user_b, bot_a, knowledge_entry):
        client.force_login(user_b)
        resp = client.post(reverse("knowledge-delete", kwargs={"bot_pk": bot_a.pk, "pk": knowledge_entry.pk}))
        assert resp.status_code == 404


@pytest.mark.django_db
class TestBotActivation:
    def test_activate_toggles_flag(self, client, user_a, bot_a):
        bot_a.is_active = False
        bot_a.save()
        client.force_login(user_a)
        client.post(reverse("bot-activate", kwargs={"pk": bot_a.pk}))
        bot_a.refresh_from_db()
        assert bot_a.is_active is True

    def test_deactivate_toggles_flag(self, client, user_a, bot_a):
        bot_a.is_active = True
        bot_a.save()
        client.force_login(user_a)
        client.post(reverse("bot-activate", kwargs={"pk": bot_a.pk}))
        bot_a.refresh_from_db()
        assert bot_a.is_active is False

    def test_user_b_cannot_activate_user_a_bot(self, client, user_b, bot_a):
        client.force_login(user_b)
        resp = client.post(reverse("bot-activate", kwargs={"pk": bot_a.pk}))
        assert resp.status_code == 404
