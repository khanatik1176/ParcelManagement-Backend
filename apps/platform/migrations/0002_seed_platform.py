from decimal import Decimal

from django.db import migrations


PERMISSIONS = [
    ("parcels.view", "View parcels", "Parcels"),
    ("parcels.manage", "Manage parcels", "Parcels"),
    ("users.manage", "Manage users", "Users"),
    ("branches.manage", "Manage branches", "Branches"),
    ("pricing.manage", "Manage pricing", "Commerce"),
    ("finance.manage", "Manage finance", "Commerce"),
    ("reports.view", "View reports", "Commerce"),
    ("notifications.manage", "Manage notifications", "Platform"),
    ("settings.manage", "Manage settings", "Platform"),
    ("roles.manage", "Manage roles", "Platform"),
    ("audit.view", "View audit logs", "Platform"),
    ("backup.manage", "Manage backups", "Platform"),
]

ROLE_DEFAULTS = {
    "SUPER_ADMIN": [p[0] for p in PERMISSIONS],
    "MANAGER": [
        "parcels.view",
        "parcels.manage",
        "users.manage",
        "reports.view",
        "notifications.manage",
    ],
    "CUSTOMER": ["parcels.view", "parcels.manage"],
    "DELIVERY_MAN": ["parcels.view", "parcels.manage"],
    "RECEIVER": ["parcels.view"],
}

PRICING = [
    ("Standard base delivery", "BASE", "60", "0", None, None, "", 10),
    ("Weight surcharge", "WEIGHT", "10", "0", "0", None, "", 20),
    ("Distance surcharge", "DISTANCE", "5", "0", None, None, "", 30),
    ("COD handling fee", "COD", "20", "1", None, None, "", 40),
    ("Express surcharge", "EXPRESS", "50", "10", None, None, "", 50),
]

TEMPLATES = [
    (
        "Parcel created",
        "PARCEL_CREATED",
        "IN_APP",
        "Parcel {{tracking_number}} created",
        "Your parcel {{tracking_number}} for {{recipient_name}} is now {{status}}.",
    ),
    (
        "Parcel status update",
        "PARCEL_STATUS_CHANGED",
        "IN_APP",
        "Parcel {{tracking_number}} updated",
        "Status changed from {{old_status}} to {{status}}.",
    ),
    (
        "Receiver parcel update",
        "RECEIVER_PARCEL_UPDATE",
        "IN_APP",
        "Incoming parcel {{tracking_number}}",
        "Your parcel is now {{status}}.",
    ),
    (
        "Parcel created SMS",
        "PARCEL_CREATED",
        "SMS",
        "",
        "Parcel {{tracking_number}} created. Status: {{status}}.",
    ),
]


def seed(apps, schema_editor):
    Permission = apps.get_model("platform", "Permission")
    Role = apps.get_model("roles", "Role")
    RolePermission = apps.get_model("platform", "RolePermission")
    PricingRule = apps.get_model("platform", "PricingRule")
    NotificationTemplate = apps.get_model("platform", "NotificationTemplate")
    SystemSettings = apps.get_model("platform", "SystemSettings")

    SystemSettings.objects.get_or_create(pk=1)

    perm_map = {}
    for code, name, module in PERMISSIONS:
        obj, _ = Permission.objects.get_or_create(
            code=code, defaults={"name": name, "module": module}
        )
        perm_map[code] = obj

    for role_code, codes in ROLE_DEFAULTS.items():
        role = Role.objects.filter(code=role_code).first()
        if not role:
            continue
        for code in codes:
            RolePermission.objects.get_or_create(
                role=role, permission=perm_map[code], defaults={"allowed": True}
            )

    if not PricingRule.objects.exists():
        for name, rule_type, amount, percent, min_w, max_w, area, priority in PRICING:
            PricingRule.objects.create(
                name=name,
                rule_type=rule_type,
                amount=Decimal(amount),
                percent=Decimal(percent),
                min_weight_kg=Decimal(min_w) if min_w is not None else None,
                max_weight_kg=Decimal(max_w) if max_w is not None else None,
                area_name=area,
                priority=priority,
                is_active=True,
            )

    for name, event_key, channel, subject, body in TEMPLATES:
        NotificationTemplate.objects.get_or_create(
            event_key=event_key,
            channel=channel,
            defaults={"name": name, "subject": subject, "body": body, "is_active": True},
        )


def unseed(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("platform", "0001_initial"),
        ("roles", "0002_seed_roles"),
    ]

    operations = [migrations.RunPython(seed, unseed)]
