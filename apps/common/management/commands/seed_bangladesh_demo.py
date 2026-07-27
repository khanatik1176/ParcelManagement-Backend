from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta

from apps.branches.models import Branch
from apps.parcels.models import Parcel, ParcelEvent
from apps.platform.models import SystemSettings
from apps.roles.models import Role

User = get_user_model()


BRANCHES = [
    {
        "code": "DHA-GUL",
        "name": "Dhaka · Gulshan Hub",
        "address": "Road 53, Gulshan-2, Dhaka 1212",
        "phone": "+8809612345001",
        "email": "gulshan@corvora.com.bd",
        "coverage_area": "Gulshan, Banani, Baridhara, Niketan",
    },
    {
        "code": "DHA-MIR",
        "name": "Dhaka · Mirpur Hub",
        "address": "Mirpur-10 Roundabout, Dhaka 1216",
        "phone": "+8809612345002",
        "email": "mirpur@corvora.com.bd",
        "coverage_area": "Mirpur, Pallabi, Kazipara, Shewrapara",
    },
    {
        "code": "CTG-AGR",
        "name": "Chattogram · Agrabad Hub",
        "address": "Agrabad C/A, Chattogram 4100",
        "phone": "+8809612345003",
        "email": "ctg@corvora.com.bd",
        "coverage_area": "Agrabad, Nasirabad, Khulshi, Halishahar",
    },
    {
        "code": "SYL-ZIN",
        "name": "Sylhet · Zindabazar Hub",
        "address": "Zindabazar, Sylhet 3100",
        "phone": "+8809612345004",
        "email": "sylhet@corvora.com.bd",
        "coverage_area": "Zindabazar, Amberkhana, Subid Bazar",
    },
]


USERS = [
    {
        "username": "admin",
        "password": "admin123",
        "role": Role.Code.SUPER_ADMIN,
        "first_name": "Ayesha",
        "last_name": "Rahman",
        "email": "admin@corvora.com.bd",
        "phone": "+8801711000001",
        "branch_code": None,
    },
    {
        "username": "manager.dhaka",
        "password": "manager123",
        "role": Role.Code.MANAGER,
        "first_name": "Tanvir",
        "last_name": "Hasan",
        "email": "manager.dhaka@corvora.com.bd",
        "phone": "+8801711000002",
        "branch_code": "DHA-GUL",
    },
    {
        "username": "manager.ctg",
        "password": "manager123",
        "role": Role.Code.MANAGER,
        "first_name": "Nusrat",
        "last_name": "Jahan",
        "email": "manager.ctg@corvora.com.bd",
        "phone": "+8801711000003",
        "branch_code": "CTG-AGR",
    },
    {
        "username": "rider.rafiq",
        "password": "rider123",
        "role": Role.Code.DELIVERY_MAN,
        "first_name": "Rafiq",
        "last_name": "Islam",
        "email": "rafiq@corvora.com.bd",
        "phone": "+8801711000004",
        "branch_code": "DHA-GUL",
    },
    {
        "username": "rider.sabina",
        "password": "rider123",
        "role": Role.Code.DELIVERY_MAN,
        "first_name": "Sabina",
        "last_name": "Akter",
        "email": "sabina@corvora.com.bd",
        "phone": "+8801711000005",
        "branch_code": "DHA-MIR",
    },
    {
        "username": "merchant.dhaka",
        "password": "customer123",
        "role": Role.Code.CUSTOMER,
        "first_name": "Farhan",
        "last_name": "Chowdhury",
        "email": "farhan@stylemart.bd",
        "phone": "+8801711000006",
        "branch_code": "DHA-GUL",
    },
    {
        "username": "merchant.ctg",
        "password": "customer123",
        "role": Role.Code.CUSTOMER,
        "first_name": "Lamia",
        "last_name": "Sultana",
        "email": "lamia@baycraft.bd",
        "phone": "+8801711000007",
        "branch_code": "CTG-AGR",
    },
    {
        "username": "receiver.riya",
        "password": "receiver123",
        "role": Role.Code.RECEIVER,
        "first_name": "Riya",
        "last_name": "Ahmed",
        "email": "riya@gmail.com",
        "phone": "+8801811000099",
        "branch_code": None,
    },
]


class Command(BaseCommand):
    help = "Seed Bangladesh demo branches, users, and sample parcels for Corvora."

    def handle(self, *args, **options):
        settings = SystemSettings.get_solo()
        settings.company_name = "Corvora Bangladesh"
        settings.company_email = "hello@corvora.com.bd"
        settings.company_phone = "+8809612345000"
        settings.company_address = "Level 6, Gulshan Avenue, Dhaka 1212, Bangladesh"
        settings.currency = "BDT"
        settings.language = "bn-en"
        settings.save()

        branch_map = {}
        for row in BRANCHES:
            branch, _ = Branch.objects.update_or_create(
                code=row["code"],
                defaults={
                    "name": row["name"],
                    "address": row["address"],
                    "phone": row["phone"],
                    "email": row["email"],
                    "coverage_area": row["coverage_area"],
                    "status": Branch.Status.ACTIVE,
                },
            )
            branch_map[row["code"]] = branch
            self.stdout.write(f"Branch ready: {branch.code}")

        # Keep legacy MAIN if present
        if not Branch.objects.filter(code="MAIN").exists():
            Branch.objects.create(
                code="MAIN",
                name="Dhaka · Central Ops",
                address="Motijheel C/A, Dhaka 1000",
                phone="+8809612345099",
                email="ops@corvora.com.bd",
                coverage_area="Motijheel, Paltan, Segunbagicha",
                status=Branch.Status.ACTIVE,
            )

        user_map = {}
        for row in USERS:
            role = Role.objects.get(code=row["role"])
            branch = branch_map.get(row["branch_code"]) if row["branch_code"] else None
            user, created = User.objects.get_or_create(
                username=row["username"],
                defaults={
                    "email": row["email"],
                    "first_name": row["first_name"],
                    "last_name": row["last_name"],
                    "phone": row["phone"],
                    "role": role,
                    "branch": branch,
                    "is_staff": row["role"] == Role.Code.SUPER_ADMIN,
                    "is_superuser": row["role"] == Role.Code.SUPER_ADMIN,
                },
            )
            user.email = row["email"]
            user.first_name = row["first_name"]
            user.last_name = row["last_name"]
            user.phone = row["phone"]
            user.role = role
            user.branch = branch
            user.set_password(row["password"])
            user.is_active = True
            user.is_suspended = False
            if row["role"] == Role.Code.SUPER_ADMIN:
                user.is_staff = True
                user.is_superuser = True
            user.save()
            user_map[row["username"]] = user
            self.stdout.write(f"User ready: {user.username} ({'created' if created else 'updated'})")

        # Assign managers to branches
        gul = branch_map["DHA-GUL"]
        gul.manager = user_map["manager.dhaka"]
        gul.save(update_fields=["manager"])
        ctg = branch_map["CTG-AGR"]
        ctg.manager = user_map["manager.ctg"]
        ctg.save(update_fields=["manager"])

        merchant = user_map["merchant.dhaka"]
        rider = user_map["rider.rafiq"]
        receiver = user_map["receiver.riya"]

        samples = [
            {
                "tracking_number": "CVBD260727DEMO01",
                "status": Parcel.Status.OUT_FOR_DELIVERY,
                "recipient_name": "Riya Ahmed",
                "recipient_phone": "+8801811000099",
                "recipient_address": "House 12, Road 4, Dhanmondi, Dhaka 1209",
                "recipient_area": "Dhanmondi",
                "cod_amount": Decimal("1450.00"),
                "delivery_charge": Decimal("80.00"),
                "weight_kg": Decimal("1.20"),
                "product_type": "Apparel",
                "events": [
                    (Parcel.Status.PENDING, "Booking received at Gulshan Hub"),
                    (Parcel.Status.PICKED, "Picked from StyleMart warehouse"),
                    (Parcel.Status.RECEIVED_AT_HUB, "Sorted at Dhaka Gulshan Hub"),
                    (Parcel.Status.ASSIGNED, "Assigned to rider Rafiq"),
                    (Parcel.Status.OUT_FOR_DELIVERY, "Out for delivery in Dhanmondi"),
                ],
            },
            {
                "tracking_number": "CVBD260727DEMO02",
                "status": Parcel.Status.IN_TRANSIT,
                "recipient_name": "Karim Hossain",
                "recipient_phone": "+8801911222333",
                "recipient_address": "GEC Circle, Chattogram",
                "recipient_area": "GEC",
                "cod_amount": Decimal("890.00"),
                "delivery_charge": Decimal("120.00"),
                "weight_kg": Decimal("2.50"),
                "product_type": "Electronics accessory",
                "events": [
                    (Parcel.Status.PENDING, "Merchant booking confirmed"),
                    (Parcel.Status.PICKED, "Picked from merchant"),
                    (Parcel.Status.IN_TRANSIT, "Line-haul to Chattogram Agrabad Hub"),
                ],
            },
            {
                "tracking_number": "CVBD260727DEMO03",
                "status": Parcel.Status.DELIVERED,
                "recipient_name": "Mitu Begum",
                "recipient_phone": "+8801712345678",
                "recipient_address": "Uttara Sector 7, Dhaka",
                "recipient_area": "Uttara",
                "cod_amount": Decimal("0.00"),
                "delivery_charge": Decimal("70.00"),
                "weight_kg": Decimal("0.80"),
                "product_type": "Documents",
                "events": [
                    (Parcel.Status.PENDING, "Created"),
                    (Parcel.Status.PICKED, "Picked"),
                    (Parcel.Status.OUT_FOR_DELIVERY, "Out for delivery"),
                    (Parcel.Status.DELIVERED, "Delivered successfully"),
                ],
            },
        ]

        for sample in samples:
            parcel, created = Parcel.objects.update_or_create(
                tracking_number=sample["tracking_number"],
                defaults={
                    "sender": merchant,
                    "customer": merchant,
                    "branch": gul,
                    "manager": user_map["manager.dhaka"],
                    "deliveryman": rider,
                    "receiver": receiver if "Riya" in sample["recipient_name"] else None,
                    "recipient_name": sample["recipient_name"],
                    "recipient_phone": sample["recipient_phone"],
                    "recipient_address": sample["recipient_address"],
                    "recipient_area": sample["recipient_area"],
                    "status": sample["status"],
                    "cod_amount": sample["cod_amount"],
                    "delivery_charge": sample["delivery_charge"],
                    "weight_kg": sample["weight_kg"],
                    "product_type": sample["product_type"],
                    "is_deleted": False,
                },
            )
            if created or not parcel.events.exists():
                parcel.events.all().delete()
                now = timezone.now()
                for idx, (status, note) in enumerate(sample["events"]):
                    ParcelEvent.objects.create(
                        parcel=parcel,
                        status=status,
                        note=note,
                        created_by=user_map["manager.dhaka"],
                        created_at=now - timedelta(hours=12 - idx * 2),
                    )
            self.stdout.write(f"Parcel ready: {parcel.tracking_number}")

        # Align legacy accounts passwords for convenience
        for username, password in (
            ("manager1", "manager123"),
            ("rider1", "rider123"),
        ):
            legacy = User.objects.filter(username=username).first()
            if legacy:
                legacy.set_password(password)
                legacy.save(update_fields=["password"])

        self.stdout.write(self.style.SUCCESS("Bangladesh demo data seeded for Corvora."))
