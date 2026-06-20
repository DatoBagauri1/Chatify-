import pytest
from django.urls import reverse

from businesses.models import Business


@pytest.mark.django_db
class TestBusinessOwnerScoping:
    def test_user_only_sees_own_businesses(self, client, user_a, user_b, business_a, business_b):
        client.force_login(user_a)
        resp = client.get(reverse("business-list"))
        assert resp.status_code == 200
        qs = resp.context["businesses"]
        assert business_a in qs
        assert business_b not in qs

    def test_user_b_cannot_edit_user_a_business(self, client, user_b, business_a):
        client.force_login(user_b)
        resp = client.get(reverse("business-update", kwargs={"pk": business_a.pk}))
        assert resp.status_code == 404

    def test_user_b_cannot_delete_user_a_business(self, client, user_b, business_a):
        client.force_login(user_b)
        resp = client.post(reverse("business-delete", kwargs={"pk": business_a.pk}))
        assert resp.status_code == 404

    def test_create_business_sets_owner(self, client, user_a):
        client.force_login(user_a)
        resp = client.post(reverse("business-create"), {
            "name": "My New Biz",
            "industry": "retail",
            "description": "A test business",
        })
        assert resp.status_code == 302
        biz = Business.objects.get(name="My New Biz")
        assert biz.owner == user_a

    def test_unauthenticated_redirected_from_list(self, client):
        resp = client.get(reverse("business-list"))
        assert resp.status_code == 302
        assert "/login/" in resp["Location"]
