import pytest

from accounts.models import CustomUser, PromoCode
from businesses.models import Business
from bots.models import Bot, KnowledgeEntry


@pytest.fixture
def promo_code(db):
    return PromoCode.objects.create(code="welcome10", is_active=True, max_uses=10)


@pytest.fixture
def user_a(db):
    return CustomUser.objects.create_user(email="a@test.com", password="pass1234!")


@pytest.fixture
def user_b(db):
    return CustomUser.objects.create_user(email="b@test.com", password="pass1234!")


@pytest.fixture
def business_a(db, user_a):
    return Business.objects.create(owner=user_a, name="Acme Corp", industry="retail")


@pytest.fixture
def business_b(db, user_b):
    return Business.objects.create(owner=user_b, name="Globex", industry="technology")


@pytest.fixture
def bot_a(db, business_a):
    return Bot.objects.create(
        business=business_a,
        name="Acme Bot",
        is_active=True,
        fallback_message="Sorry, I don't know.",
    )


@pytest.fixture
def bot_b(db, business_b):
    return Bot.objects.create(
        business=business_b,
        name="Globex Bot",
        is_active=True,
        fallback_message="No answer.",
    )


@pytest.fixture
def knowledge_entry(db, bot_a):
    entry = KnowledgeEntry(
        bot=bot_a,
        question="What are your opening hours?",
        answer="We are open Monday to Friday, 9am to 5pm.",
    )
    # Save without triggering embedding (avoids model download in tests)
    KnowledgeEntry.objects.bulk_create([entry])
    return KnowledgeEntry.objects.filter(bot=bot_a).first()
