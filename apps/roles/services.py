from apps.roles.models import Role

ROLE_SEED = (
    {
        "code": Role.Code.SUPER_ADMIN,
        "name": "SuperAdmin",
        "description": "Full system access across all branches and settings.",
    },
    {
        "code": Role.Code.MANAGER,
        "name": "Manager",
        "description": "Branch admin. Manages parcels, staff, and customers for a branch.",
    },
    {
        "code": Role.Code.CUSTOMER,
        "name": "Customer",
        "description": "Creates and tracks personal parcels.",
    },
    {
        "code": Role.Code.DELIVERY_MAN,
        "name": "DeliveryMan",
        "description": "Assigned deliveries and status updates in the field.",
    },
    {
        "code": Role.Code.RECEIVER,
        "name": "Receiver",
        "description": "Parcel recipient. Tracks incoming deliveries, confirms or refuses receipt.",
    },
)


def seed_roles(*, update_existing: bool = True) -> None:
    for item in ROLE_SEED:
        Role.objects.update_or_create(
            code=item["code"],
            defaults={
                "name": item["name"],
                "description": item["description"],
                "is_active": True,
            }
            if update_existing
            else {
                "name": item["name"],
                "description": item["description"],
                "is_active": True,
            },
        )
