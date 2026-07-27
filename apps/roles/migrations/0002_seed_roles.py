from django.db import migrations


ROLE_SEED = (
    {
        "code": "SUPER_ADMIN",
        "name": "SuperAdmin",
        "description": "Full system access across all branches and settings.",
    },
    {
        "code": "MANAGER",
        "name": "Manager",
        "description": "Branch admin. Manages parcels, staff, and customers for a branch.",
    },
    {
        "code": "CUSTOMER",
        "name": "Customer",
        "description": "Creates and tracks personal parcels.",
    },
    {
        "code": "DELIVERY_MAN",
        "name": "DeliveryMan",
        "description": "Assigned deliveries and status updates in the field.",
    },
)


def seed_roles(apps, schema_editor):
    Role = apps.get_model("roles", "Role")
    for item in ROLE_SEED:
        Role.objects.update_or_create(
            code=item["code"],
            defaults={
                "name": item["name"],
                "description": item["description"],
                "is_active": True,
            },
        )


def unseed_roles(apps, schema_editor):
    Role = apps.get_model("roles", "Role")
    Role.objects.filter(code__in=[item["code"] for item in ROLE_SEED]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("roles", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_roles, unseed_roles),
    ]
