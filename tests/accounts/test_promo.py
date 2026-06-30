import pytest
from django.urls import reverse

from accounts.models import CustomUser, PromoCode

REG = lambda **kw: {  # noqa: E731
    "email": kw.get("email", "p@test.com"),
    "password1": "StrongPass123!",
    "password2": "StrongPass123!",
    "promo_code": kw.get("code", ""),
}


@pytest.mark.django_db
class TestPromoCodeModel:
    def test_is_valid_true_when_active_and_under_cap(self):
        p = PromoCode.objects.create(code="abc", max_uses=2, times_used=1)
        assert p.is_valid is True
        assert p.uses_remaining == 1

    def test_is_valid_false_when_exhausted(self):
        p = PromoCode.objects.create(code="abc", max_uses=1, times_used=1)
        assert p.is_valid is False
        assert p.uses_remaining == 0

    def test_code_is_lowercased_on_save(self):
        p = PromoCode.objects.create(code="  MixedCase  ", max_uses=1)
        assert p.code == "mixedcase"

    def test_redeem_increments_times_used(self):
        PromoCode.objects.create(code="go", max_uses=3)
        promo = PromoCode.redeem("GO")
        assert promo is not None
        promo.refresh_from_db()
        assert promo.times_used == 1

    def test_redeem_returns_none_when_exhausted(self):
        PromoCode.objects.create(code="one", max_uses=1)
        assert PromoCode.redeem("one") is not None       # first use ok
        assert PromoCode.redeem("one") is None            # second use blocked

    def test_redeem_returns_none_when_inactive(self):
        PromoCode.objects.create(code="off", max_uses=5, is_active=False)
        assert PromoCode.redeem("off") is None

    def test_redeem_returns_none_for_missing_code(self):
        assert PromoCode.redeem("nope") is None
        assert PromoCode.redeem("") is None


@pytest.mark.django_db
class TestRegistrationGate:
    def test_valid_code_creates_user_and_subscribes(self, client):
        PromoCode.objects.create(code="valid1", max_uses=1)
        resp = client.post(reverse("register"), REG(email="ok@test.com", code="valid1"))
        assert resp.status_code == 302
        user = CustomUser.objects.get(email="ok@test.com")
        assert user.is_subscribed is True
        assert user.subscription_source == "promo"
        assert PromoCode.objects.get(code="valid1").times_used == 1

    def test_missing_code_rejected(self, client):
        resp = client.post(reverse("register"), REG(email="no@test.com", code=""))
        assert resp.status_code == 200
        assert resp.context["form"].errors.get("promo_code")
        assert not CustomUser.objects.filter(email="no@test.com").exists()

    def test_invalid_code_rejected(self, client):
        resp = client.post(reverse("register"), REG(email="no@test.com", code="bogus"))
        assert resp.status_code == 200
        assert resp.context["form"].errors.get("promo_code")
        assert not CustomUser.objects.filter(email="no@test.com").exists()

    def test_code_at_max_uses_rejected(self, client):
        PromoCode.objects.create(code="full", max_uses=1, times_used=1)
        resp = client.post(reverse("register"), REG(email="no@test.com", code="full"))
        assert resp.status_code == 200
        assert resp.context["form"].errors.get("promo_code")
        assert not CustomUser.objects.filter(email="no@test.com").exists()

    def test_inactive_code_rejected(self, client):
        PromoCode.objects.create(code="dead", max_uses=5, is_active=False)
        resp = client.post(reverse("register"), REG(email="no@test.com", code="dead"))
        assert resp.status_code == 200
        assert resp.context["form"].errors.get("promo_code")
        assert not CustomUser.objects.filter(email="no@test.com").exists()

    def test_code_is_case_insensitive(self, client):
        PromoCode.objects.create(code="caps", max_uses=1)
        resp = client.post(reverse("register"), REG(email="ok@test.com", code="CAPS"))
        assert resp.status_code == 302
        assert CustomUser.objects.filter(email="ok@test.com").exists()

    def test_single_use_code_blocks_second_registration(self, client):
        PromoCode.objects.create(code="solo", max_uses=1)
        r1 = client.post(reverse("register"), REG(email="first@test.com", code="solo"))
        assert r1.status_code == 302
        r2 = client.post(reverse("register"), REG(email="second@test.com", code="solo"))
        assert r2.status_code == 200
        assert not CustomUser.objects.filter(email="second@test.com").exists()

    def test_registration_without_code_rejected(self, client):
        resp = client.post(reverse("register"), {
            "email": "no@test.com", "password1": "StrongPass123!",
            "password2": "StrongPass123!",
        })
        assert resp.status_code == 200
        assert resp.context["form"].errors.get("promo_code")
        assert not CustomUser.objects.filter(email="no@test.com").exists()

    def test_seeded_testcode87_works(self, client):
        # The migration seeds "testcode87"; it must let an account be created.
        resp = client.post(reverse("register"), {
            "email": "real@test.com", "password1": "StrongPass123!",
            "password2": "StrongPass123!", "promo_code": "testcode87",
        })
        assert resp.status_code == 302
        assert CustomUser.objects.get(email="real@test.com").is_subscribed
