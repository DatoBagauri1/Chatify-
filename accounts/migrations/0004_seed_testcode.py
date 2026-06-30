from django.db import migrations


def seed_promo(apps, schema_editor):
    PromoCode = apps.get_model("accounts", "PromoCode")
    PromoCode.objects.get_or_create(
        code="testcode87",
        defaults={"is_active": True, "max_uses": 1000, "times_used": 0},
    )


def unseed_promo(apps, schema_editor):
    PromoCode = apps.get_model("accounts", "PromoCode")
    PromoCode.objects.filter(code="testcode87").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0003_promocode"),
    ]

    operations = [
        migrations.RunPython(seed_promo, unseed_promo),
    ]
