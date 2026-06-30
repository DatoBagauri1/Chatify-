import pytest
from django.urls import reverse


@pytest.mark.django_db
class TestSubscriptionGate:
    def test_unsubscribed_user_redirected_from_bot_create(self, client, user_a):
        client.force_login(user_a)
        resp = client.get(reverse("bot-create"))
        assert resp.status_code == 302
        assert reverse("pricing") in resp.url
        assert "next" in resp.url

    def test_subscribed_user_can_reach_bot_create(self, client, user_a):
        user_a.activate_subscription(source="paid")
        client.force_login(user_a)
        resp = client.get(reverse("bot-create"))
        assert resp.status_code == 200

    def test_anonymous_user_redirected_to_login_not_pricing(self, client):
        resp = client.get(reverse("bot-create"))
        assert resp.status_code == 302
        assert reverse("login") in resp.url


@pytest.mark.django_db
class TestSubscriptionActivation:
    def test_valid_promo_code_activates_subscription(self, client, user_a, settings):
        settings.SUBSCRIPTION_PROMO_CODE = "testcode87"
        client.force_login(user_a)
        resp = client.post(reverse("pricing"), {"action": "promo", "promo_code": "testcode87"})
        assert resp.status_code == 302
        user_a.refresh_from_db()
        assert user_a.is_subscribed is True
        assert user_a.subscription_source == "promo"

    def test_promo_code_is_case_insensitive(self, client, user_a, settings):
        settings.SUBSCRIPTION_PROMO_CODE = "testcode87"
        client.force_login(user_a)
        client.post(reverse("pricing"), {"action": "promo", "promo_code": "TESTCODE87"})
        user_a.refresh_from_db()
        assert user_a.is_subscribed is True

    def test_invalid_promo_code_does_not_activate(self, client, user_a):
        client.force_login(user_a)
        resp = client.post(reverse("pricing"), {"action": "promo", "promo_code": "wrong"})
        assert resp.status_code == 200
        assert resp.context["promo_error"] is True
        user_a.refresh_from_db()
        assert user_a.is_subscribed is False

    def test_no_purchase_path_exists(self, client, user_a):
        # The mock-purchase path was removed; a "buy" action does nothing.
        client.force_login(user_a)
        resp = client.post(reverse("pricing"), {"action": "buy"})
        assert resp.status_code == 302
        user_a.refresh_from_db()
        assert user_a.is_subscribed is False

    def test_anonymous_post_redirects_to_login(self, client):
        resp = client.post(reverse("pricing"), {"action": "promo", "promo_code": "x"})
        assert resp.status_code == 302
        assert reverse("login") in resp.url

    def test_next_is_honored_after_activation(self, client, user_a, settings):
        settings.SUBSCRIPTION_PROMO_CODE = "testcode87"
        client.force_login(user_a)
        target = reverse("bot-create")
        resp = client.post(reverse("pricing"), {"action": "promo", "promo_code": "testcode87", "next": target})
        assert resp.status_code == 302
        assert resp.url == target

    def test_open_redirect_next_is_rejected(self, client, user_a, settings):
        settings.SUBSCRIPTION_PROMO_CODE = "testcode87"
        client.force_login(user_a)
        resp = client.post(reverse("pricing"), {"action": "promo", "promo_code": "testcode87", "next": "https://evil.example/x"})
        assert resp.status_code == 302
        assert resp.url == reverse("dashboard")
