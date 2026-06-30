import pytest
from django.urls import reverse


@pytest.mark.django_db
class TestRegistration:
    def test_register_new_user(self, client, promo_code):
        resp = client.post(reverse("register"), {
            "email": "new@test.com",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
            "promo_code": "welcome10",
        })
        assert resp.status_code == 302
        assert resp["Location"] == reverse("login")

    def test_register_duplicate_email_fails(self, client, user_a):
        resp = client.post(reverse("register"), {
            "email": "a@test.com",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
        })
        assert resp.status_code == 200
        assert resp.context["form"].errors

    def test_register_password_mismatch_fails(self, client):
        resp = client.post(reverse("register"), {
            "email": "x@test.com",
            "password1": "StrongPass123!",
            "password2": "DifferentPass456!",
        })
        assert resp.status_code == 200
        assert resp.context["form"].errors


@pytest.mark.django_db
class TestLogin:
    def test_valid_login_redirects(self, client, user_a):
        resp = client.post(reverse("login"), {
            "username": "a@test.com",
            "password": "pass1234!",
        })
        assert resp.status_code == 302

    def test_invalid_password_fails(self, client, user_a):
        resp = client.post(reverse("login"), {
            "username": "a@test.com",
            "password": "wrongpassword",
        })
        assert resp.status_code == 200
        assert resp.context["form"].errors

    def test_unknown_email_fails(self, client):
        resp = client.post(reverse("login"), {
            "username": "nobody@test.com",
            "password": "pass",
        })
        assert resp.status_code == 200


@pytest.mark.django_db
class TestDashboard:
    def test_dashboard_requires_authentication(self, client):
        resp = client.get(reverse("dashboard"))
        assert resp.status_code == 302
        assert "/login/" in resp["Location"]

    def test_authenticated_user_reaches_dashboard(self, client, user_a):
        client.force_login(user_a)
        resp = client.get(reverse("dashboard"))
        assert resp.status_code == 200

    def test_logout_via_post(self, client, user_a):
        client.force_login(user_a)
        resp = client.post(reverse("logout"))
        assert resp.status_code == 302
        # After logout, dashboard is inaccessible
        resp2 = client.get(reverse("dashboard"))
        assert resp2.status_code == 302
