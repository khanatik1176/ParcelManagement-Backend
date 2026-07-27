import django.db.models.deletion
from django.db import migrations, models


LEGACY_ROLE_MAP = {
    "ADMIN": "SUPER_ADMIN",
    "STAFF": "MANAGER",
    "CUSTOMER": "CUSTOMER",
    "SUPER_ADMIN": "SUPER_ADMIN",
    "MANAGER": "MANAGER",
    "DELIVERY_MAN": "DELIVERY_MAN",
}


def forwards_assign_roles(apps, schema_editor):
    User = apps.get_model("users", "User")
    Role = apps.get_model("roles", "Role")
    roles_by_code = {role.code: role for role in Role.objects.all()}
    customer = roles_by_code.get("CUSTOMER")
    super_admin = roles_by_code.get("SUPER_ADMIN")

    for user in User.objects.all():
        legacy = getattr(user, "legacy_role", None)
        mapped = LEGACY_ROLE_MAP.get(legacy)
        if mapped and mapped in roles_by_code:
            user.role = roles_by_code[mapped]
        elif user.is_superuser and super_admin:
            user.role = super_admin
        else:
            user.role = customer
        user.save(update_fields=["role"])


def backwards_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("roles", "0002_seed_roles"),
        ("users", "0001_initial"),
    ]

    operations = [
        migrations.RenameField(
            model_name="user",
            old_name="role",
            new_name="legacy_role",
        ),
        migrations.AddField(
            model_name="user",
            name="role",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="users",
                to="roles.role",
            ),
        ),
        migrations.RunPython(forwards_assign_roles, backwards_noop),
        migrations.RemoveField(
            model_name="user",
            name="legacy_role",
        ),
    ]
