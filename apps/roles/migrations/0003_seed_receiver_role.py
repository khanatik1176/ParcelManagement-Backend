from django.db import migrations


def seed_receiver_role(apps, schema_editor):
    Role = apps.get_model("roles", "Role")
    Role.objects.update_or_create(
        code="RECEIVER",
        defaults={
            "name": "Receiver",
            "description": "Parcel recipient. Tracks incoming deliveries, confirms or refuses receipt.",
            "is_active": True,
        },
    )


def unseed_receiver_role(apps, schema_editor):
    Role = apps.get_model("roles", "Role")
    Role.objects.filter(code="RECEIVER").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("roles", "0002_seed_roles"),
    ]

    operations = [
        migrations.RunPython(seed_receiver_role, unseed_receiver_role),
    ]
