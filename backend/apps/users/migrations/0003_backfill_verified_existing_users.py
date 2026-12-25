"""Mark pre-Task-012 existing user accounts as email-verified."""

from django.db import migrations
from django.db.models import F


def mark_existing_users_verified(apps, schema_editor):
    User = apps.get_model("users", "User")
    User.objects.filter(is_email_verified=False).update(
        is_email_verified=True,
        email_verified_at=F("date_joined"),
    )


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("users", "0002_user_email_verified_at_user_is_email_verified_and_more"),
    ]

    operations = [
        migrations.RunPython(mark_existing_users_verified, noop_reverse),
    ]
