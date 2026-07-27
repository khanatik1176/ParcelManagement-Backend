from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.branches.models import Branch
from apps.customer_api.models import CustomerProfile
from apps.deliveryman_api.models import DeliverymanProfile, ParcelAssignment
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
        "coverage_area": "Gulshan, Banani, Baridhara, Niketan, Badda",
        "manager_username": "manager.dhaka",
    },
    {
        "code": "DHA-MIR",
        "name": "Dhaka · Mirpur Hub",
        "address": "Mirpur-10 Roundabout, Dhaka 1216",
        "phone": "+8809612345002",
        "email": "mirpur@corvora.com.bd",
        "coverage_area": "Mirpur, Pallabi, Kazipara, Shewrapara, Kafrul",
        "manager_username": "manager.mirpur",
    },
    {
        "code": "DHA-UTT",
        "name": "Dhaka · Uttara Hub",
        "address": "House 15, Road 7, Sector 4, Uttara, Dhaka 1230",
        "phone": "+8809612345005",
        "email": "uttara@corvora.com.bd",
        "coverage_area": "Uttara, Airport, Diabari, Tongi",
        "manager_username": "manager.uttara",
    },
    {
        "code": "CTG-AGR",
        "name": "Chattogram · Agrabad Hub",
        "address": "Agrabad C/A, Chattogram 4100",
        "phone": "+8809612345003",
        "email": "ctg@corvora.com.bd",
        "coverage_area": "Agrabad, Nasirabad, Khulshi, Halishahar, GEC",
        "manager_username": "manager.ctg",
    },
    {
        "code": "SYL-ZIN",
        "name": "Sylhet · Zindabazar Hub",
        "address": "Zindabazar, Sylhet 3100",
        "phone": "+8809612345004",
        "email": "sylhet@corvora.com.bd",
        "coverage_area": "Zindabazar, Amberkhana, Subid Bazar, Upashahar",
        "manager_username": "manager.sylhet",
    },
    {
        "code": "RAJ-SHA",
        "name": "Rajshahi · Shaheb Bazar Hub",
        "address": "Shaheb Bazar, Rajshahi 6000",
        "phone": "+8809612345006",
        "email": "rajshahi@corvora.com.bd",
        "coverage_area": "Shaheb Bazar, Boalia, Laxmipur, Kazihata",
        "manager_username": "manager.rajshahi",
    },
    {
        "code": "KHU-SON",
        "name": "Khulna · Sonadanga Hub",
        "address": "Sonadanga R/A, Khulna 9100",
        "phone": "+8809612345007",
        "email": "khulna@corvora.com.bd",
        "coverage_area": "Sonadanga, Khalishpur, Boyra, Gollamari",
        "manager_username": "manager.khulna",
    },
    {
        "code": "MAIN",
        "name": "Dhaka · Central Ops",
        "address": "Motijheel C/A, Dhaka 1000",
        "phone": "+8809612345099",
        "email": "ops@corvora.com.bd",
        "coverage_area": "Motijheel, Paltan, Segunbagicha, Wari",
        "manager_username": None,
    },
]


USERS = [
    # Super Admin — Corvora HQ, Gulshan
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
    # Managers
    {
        "username": "manager.dhaka",
        "password": "manager123",
        "role": Role.Code.MANAGER,
        "first_name": "Tanvir",
        "last_name": "Hasan",
        "email": "manager.dhaka@corvora.com.bd",
        "phone": "+8801711200101",
        "branch_code": "DHA-GUL",
    },
    {
        "username": "manager.mirpur",
        "password": "manager123",
        "role": Role.Code.MANAGER,
        "first_name": "Mehedi",
        "last_name": "Hasan",
        "email": "manager.mirpur@corvora.com.bd",
        "phone": "+8801711200102",
        "branch_code": "DHA-MIR",
    },
    {
        "username": "manager.uttara",
        "password": "manager123",
        "role": Role.Code.MANAGER,
        "first_name": "Sadia",
        "last_name": "Islam",
        "email": "manager.uttara@corvora.com.bd",
        "phone": "+8801711200103",
        "branch_code": "DHA-UTT",
    },
    {
        "username": "manager.ctg",
        "password": "manager123",
        "role": Role.Code.MANAGER,
        "first_name": "Nusrat",
        "last_name": "Jahan",
        "email": "manager.ctg@corvora.com.bd",
        "phone": "+8801711200104",
        "branch_code": "CTG-AGR",
    },
    {
        "username": "manager.sylhet",
        "password": "manager123",
        "role": Role.Code.MANAGER,
        "first_name": "Imran",
        "last_name": "Hossain",
        "email": "manager.sylhet@corvora.com.bd",
        "phone": "+8801711200105",
        "branch_code": "SYL-ZIN",
    },
    {
        "username": "manager.rajshahi",
        "password": "manager123",
        "role": Role.Code.MANAGER,
        "first_name": "Kamrul",
        "last_name": "Islam",
        "email": "manager.rajshahi@corvora.com.bd",
        "phone": "+8801711200106",
        "branch_code": "RAJ-SHA",
    },
    {
        "username": "manager.khulna",
        "password": "manager123",
        "role": Role.Code.MANAGER,
        "first_name": "Farzana",
        "last_name": "Akter",
        "email": "manager.khulna@corvora.com.bd",
        "phone": "+8801711200107",
        "branch_code": "KHU-SON",
    },
    # Riders (DeliveryMen)
    {
        "username": "rider.rafiq",
        "password": "rider123",
        "role": Role.Code.DELIVERY_MAN,
        "first_name": "Rafiq",
        "last_name": "Islam",
        "email": "rafiq@corvora.com.bd",
        "phone": "+8801811300201",
        "branch_code": "DHA-GUL",
        "vehicle_type": "Motorcycle",
        "vehicle_number": "Dhaka-Metro-GA-12-4521",
        "emergency_contact": "+8801711555001",
    },
    {
        "username": "rider.sabina",
        "password": "rider123",
        "role": Role.Code.DELIVERY_MAN,
        "first_name": "Sabina",
        "last_name": "Akter",
        "email": "sabina@corvora.com.bd",
        "phone": "+8801811300202",
        "branch_code": "DHA-MIR",
        "vehicle_type": "Motorcycle",
        "vehicle_number": "Dhaka-Metro-GA-14-8832",
        "emergency_contact": "+8801711555002",
    },
    {
        "username": "rider.karim",
        "password": "rider123",
        "role": Role.Code.DELIVERY_MAN,
        "first_name": "Abdul",
        "last_name": "Karim",
        "email": "karim@corvora.com.bd",
        "phone": "+8801811300203",
        "branch_code": "DHA-UTT",
        "vehicle_type": "Motorcycle",
        "vehicle_number": "Dhaka-Metro-GA-18-2209",
        "emergency_contact": "+8801711555003",
    },
    {
        "username": "rider.jahid",
        "password": "rider123",
        "role": Role.Code.DELIVERY_MAN,
        "first_name": "Jahid",
        "last_name": "Hasan",
        "email": "jahid@corvora.com.bd",
        "phone": "+8801811300204",
        "branch_code": "CTG-AGR",
        "vehicle_type": "Motorcycle",
        "vehicle_number": "Chattogram-Metro-KA-11-7745",
        "emergency_contact": "+8801711555004",
    },
    {
        "username": "rider.fahim",
        "password": "rider123",
        "role": Role.Code.DELIVERY_MAN,
        "first_name": "Fahim",
        "last_name": "Ahmed",
        "email": "fahim@corvora.com.bd",
        "phone": "+8801811300205",
        "branch_code": "SYL-ZIN",
        "vehicle_type": "Motorcycle",
        "vehicle_number": "Sylhet-GA-09-3318",
        "emergency_contact": "+8801711555005",
    },
    {
        "username": "rider.sohel",
        "password": "rider123",
        "role": Role.Code.DELIVERY_MAN,
        "first_name": "Sohel",
        "last_name": "Rana",
        "email": "sohel@corvora.com.bd",
        "phone": "+8801811300206",
        "branch_code": "RAJ-SHA",
        "vehicle_type": "Van",
        "vehicle_number": "Rajshahi-Cha-22-1190",
        "emergency_contact": "+8801711555006",
    },
    # Merchants (Customers)
    {
        "username": "merchant.dhaka",
        "password": "customer123",
        "role": Role.Code.CUSTOMER,
        "first_name": "Farhan",
        "last_name": "Chowdhury",
        "email": "farhan@stylemart.bd",
        "phone": "+8801911400301",
        "branch_code": "DHA-GUL",
        "business_name": "StyleMart Gulshan",
        "bank_name": "BRAC Bank",
        "bank_account": "1501203987451",
        "pickup_address": "Shop 14, Level 2, Jamuna Future Park Annex, Gulshan-1, Dhaka 1212",
    },
    {
        "username": "merchant.ctg",
        "password": "customer123",
        "role": Role.Code.CUSTOMER,
        "first_name": "Lamia",
        "last_name": "Sultana",
        "email": "lamia@baycraft.bd",
        "phone": "+8801911400302",
        "branch_code": "CTG-AGR",
        "business_name": "BayCraft Chattogram",
        "bank_name": "Dutch-Bangla Bank",
        "bank_account": "1051100012345",
        "pickup_address": "Plot 22, Agrabad Commercial Area, Chattogram 4100",
    },
    {
        "username": "merchant.sylhet",
        "password": "customer123",
        "role": Role.Code.CUSTOMER,
        "first_name": "Arif",
        "last_name": "Chowdhury",
        "email": "arif@tealeaf.bd",
        "phone": "+8801911400303",
        "branch_code": "SYL-ZIN",
        "business_name": "TeaLeaf Sylhet",
        "bank_name": "City Bank",
        "bank_account": "1402120098765",
        "pickup_address": "Holding 48, Zindabazar Main Road, Sylhet 3100",
    },
    {
        "username": "merchant.uttara",
        "password": "customer123",
        "role": Role.Code.CUSTOMER,
        "first_name": "Nabila",
        "last_name": "Khan",
        "email": "nabila@urbanwear.bd",
        "phone": "+8801911400304",
        "branch_code": "DHA-UTT",
        "business_name": "UrbanWear Uttara",
        "bank_name": "Eastern Bank",
        "bank_account": "1012055678901",
        "pickup_address": "House 22, Road 3, Sector 7, Uttara, Dhaka 1230",
    },
    {
        "username": "merchant.rajshahi",
        "password": "customer123",
        "role": Role.Code.CUSTOMER,
        "first_name": "Rashed",
        "last_name": "Khan",
        "email": "rashed@padmafresh.bd",
        "phone": "+8801911400305",
        "branch_code": "RAJ-SHA",
        "business_name": "Padma Fresh Rajshahi",
        "bank_name": "Sonali Bank",
        "bank_account": "0102200345678",
        "pickup_address": "Shaheb Bazar Road, Boalia, Rajshahi 6000",
    },
    # Receivers
    {
        "username": "receiver.riya",
        "password": "receiver123",
        "role": Role.Code.RECEIVER,
        "first_name": "Riya",
        "last_name": "Ahmed",
        "email": "riya.ahmed@gmail.com",
        "phone": "+8801811000099",
        "branch_code": None,
    },
    {
        "username": "receiver.karim",
        "password": "receiver123",
        "role": Role.Code.RECEIVER,
        "first_name": "Karim",
        "last_name": "Hossain",
        "email": "karim.hossain@gmail.com",
        "phone": "+8801911222333",
        "branch_code": None,
    },
    {
        "username": "receiver.mitu",
        "password": "receiver123",
        "role": Role.Code.RECEIVER,
        "first_name": "Mitu",
        "last_name": "Begum",
        "email": "mitu.begum@gmail.com",
        "phone": "+8801712345678",
        "branch_code": None,
    },
    {
        "username": "receiver.shafiq",
        "password": "receiver123",
        "role": Role.Code.RECEIVER,
        "first_name": "Shafiqul",
        "last_name": "Islam",
        "email": "shafiq.islam@yahoo.com",
        "phone": "+8801555123456",
        "branch_code": None,
    },
    {
        "username": "receiver.nazia",
        "password": "receiver123",
        "role": Role.Code.RECEIVER,
        "first_name": "Nazia",
        "last_name": "Sultana",
        "email": "nazia.sultana@gmail.com",
        "phone": "+8801677889900",
        "branch_code": None,
    },
]


class Command(BaseCommand):
    help = "Seed Bangladesh demo branches, users, profiles, and sample parcels for Corvora."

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

            if row["role"] == Role.Code.DELIVERY_MAN:
                DeliverymanProfile.objects.update_or_create(
                    user=user,
                    defaults={
                        "vehicle_type": row.get("vehicle_type", ""),
                        "vehicle_number": row.get("vehicle_number", ""),
                        "emergency_contact": row.get("emergency_contact", ""),
                    },
                )

            if row["role"] == Role.Code.CUSTOMER:
                CustomerProfile.objects.update_or_create(
                    user=user,
                    defaults={
                        "business_name": row.get("business_name", ""),
                        "bank_name": row.get("bank_name", ""),
                        "bank_account": row.get("bank_account", ""),
                        "pickup_address": row.get("pickup_address", ""),
                    },
                )

        for row in BRANCHES:
            manager_username = row.get("manager_username")
            if not manager_username:
                continue
            manager = user_map.get(manager_username)
            if not manager:
                continue
            branch = branch_map[row["code"]]
            branch.manager = manager
            branch.save(update_fields=["manager"])

        samples = [
            {
                "tracking_number": "CVBD260727DEMO01",
                "status": Parcel.Status.OUT_FOR_DELIVERY,
                "sender": "merchant.dhaka",
                "branch": "DHA-GUL",
                "manager": "manager.dhaka",
                "deliveryman": "rider.rafiq",
                "receiver": "receiver.riya",
                "recipient_name": "Riya Ahmed",
                "recipient_phone": "+8801811000099",
                "recipient_address": "House 12, Road 4, Dhanmondi R/A, Dhaka 1209",
                "recipient_area": "Dhanmondi",
                "recipient_landmark": "Near Satmasjid Road",
                "cod_amount": Decimal("1450.00"),
                "delivery_charge": Decimal("80.00"),
                "weight_kg": Decimal("1.20"),
                "product_type": "Apparel",
                "description": "Ladies kurtis — StyleMart order #SM-88421",
                "declared_value": Decimal("1450.00"),
                "events": [
                    (Parcel.Status.PENDING, "Booking received at Gulshan Hub"),
                    (Parcel.Status.PICKED, "Picked from StyleMart Gulshan warehouse"),
                    (Parcel.Status.RECEIVED_AT_HUB, "Sorted at Dhaka Gulshan Hub"),
                    (Parcel.Status.ASSIGNED, "Assigned to rider Rafiq Islam"),
                    (Parcel.Status.OUT_FOR_DELIVERY, "Out for delivery in Dhanmondi"),
                ],
            },
            {
                "tracking_number": "CVBD260727DEMO02",
                "status": Parcel.Status.IN_TRANSIT,
                "sender": "merchant.ctg",
                "branch": "CTG-AGR",
                "manager": "manager.ctg",
                "deliveryman": "rider.jahid",
                "receiver": "receiver.karim",
                "recipient_name": "Karim Hossain",
                "recipient_phone": "+8801911222333",
                "recipient_address": "Flat B3, GEC Circle, Chattogram 4000",
                "recipient_area": "GEC",
                "recipient_landmark": "Opposite GEC Mosque",
                "cod_amount": Decimal("890.00"),
                "delivery_charge": Decimal("120.00"),
                "weight_kg": Decimal("2.50"),
                "product_type": "Electronics accessory",
                "description": "Phone case & charger set — BayCraft order #BC-22019",
                "declared_value": Decimal("890.00"),
                "events": [
                    (Parcel.Status.PENDING, "Merchant booking confirmed at Agrabad Hub"),
                    (Parcel.Status.PICKED, "Picked from BayCraft Agrabad"),
                    (Parcel.Status.IN_TRANSIT, "In transit within Chattogram city lanes"),
                ],
            },
            {
                "tracking_number": "CVBD260727DEMO03",
                "status": Parcel.Status.DELIVERED,
                "sender": "merchant.uttara",
                "branch": "DHA-UTT",
                "manager": "manager.uttara",
                "deliveryman": "rider.karim",
                "receiver": "receiver.mitu",
                "recipient_name": "Mitu Begum",
                "recipient_phone": "+8801712345678",
                "recipient_address": "House 8, Road 12, Sector 7, Uttara, Dhaka 1230",
                "recipient_area": "Uttara",
                "recipient_landmark": "Near Sector 7 Lake",
                "cod_amount": Decimal("0.00"),
                "delivery_charge": Decimal("70.00"),
                "weight_kg": Decimal("0.80"),
                "product_type": "Documents",
                "description": "Prepaid documents — UrbanWear Uttara",
                "declared_value": Decimal("500.00"),
                "events": [
                    (Parcel.Status.PENDING, "Created at Uttara Hub"),
                    (Parcel.Status.PICKED, "Picked from UrbanWear"),
                    (Parcel.Status.OUT_FOR_DELIVERY, "Out for delivery in Uttara Sector 7"),
                    (Parcel.Status.DELIVERED, "Delivered successfully to Mitu Begum"),
                ],
            },
            {
                "tracking_number": "CVBD260727DEMO04",
                "status": Parcel.Status.RECEIVED_AT_HUB,
                "sender": "merchant.sylhet",
                "branch": "SYL-ZIN",
                "manager": "manager.sylhet",
                "deliveryman": "rider.fahim",
                "receiver": "receiver.nazia",
                "recipient_name": "Nazia Sultana",
                "recipient_phone": "+8801677889900",
                "recipient_address": "House 5, Amberkhana, Sylhet 3100",
                "recipient_area": "Amberkhana",
                "recipient_landmark": "Beside Shahjalal University gate",
                "cod_amount": Decimal("2200.00"),
                "delivery_charge": Decimal("100.00"),
                "weight_kg": Decimal("3.00"),
                "product_type": "Tea & grocery",
                "description": "Sylhet tea gift pack — TeaLeaf order #TL-44102",
                "declared_value": Decimal("2200.00"),
                "events": [
                    (Parcel.Status.PENDING, "Booking from TeaLeaf Sylhet"),
                    (Parcel.Status.PICKED, "Picked from Zindabazar shop"),
                    (Parcel.Status.RECEIVED_AT_HUB, "Received at Sylhet Zindabazar Hub"),
                ],
            },
            {
                "tracking_number": "CVBD260727DEMO05",
                "status": Parcel.Status.PENDING,
                "sender": "merchant.rajshahi",
                "branch": "RAJ-SHA",
                "manager": "manager.rajshahi",
                "deliveryman": None,
                "receiver": "receiver.shafiq",
                "recipient_name": "Shafiqul Islam",
                "recipient_phone": "+8801555123456",
                "recipient_address": "Holding 19, Laxmipur, Rajshahi 6000",
                "recipient_area": "Laxmipur",
                "recipient_landmark": "Near Padma Garden",
                "cod_amount": Decimal("650.00"),
                "delivery_charge": Decimal("90.00"),
                "weight_kg": Decimal("1.50"),
                "product_type": "Fresh produce",
                "description": "Mango box — Padma Fresh order #PF-10088",
                "declared_value": Decimal("650.00"),
                "events": [
                    (Parcel.Status.PENDING, "Awaiting pickup from Padma Fresh Rajshahi"),
                ],
            },
            {
                "tracking_number": "CVBD260727DEMO06",
                "status": Parcel.Status.FAILED,
                "sender": "merchant.dhaka",
                "branch": "DHA-MIR",
                "manager": "manager.mirpur",
                "deliveryman": "rider.sabina",
                "receiver": None,
                "recipient_name": "Hasan Mahmud",
                "recipient_phone": "+8801622334455",
                "recipient_address": "Block C, Section 11, Mirpur, Dhaka 1216",
                "recipient_area": "Mirpur",
                "recipient_landmark": "Near Mirpur Stadium",
                "cod_amount": Decimal("1890.00"),
                "delivery_charge": Decimal("80.00"),
                "weight_kg": Decimal("2.00"),
                "product_type": "Apparel",
                "description": "Mens shirt set — StyleMart order #SM-90110",
                "declared_value": Decimal("1890.00"),
                "events": [
                    (Parcel.Status.PENDING, "Booking at Mirpur Hub"),
                    (Parcel.Status.PICKED, "Picked from StyleMart"),
                    (Parcel.Status.ASSIGNED, "Assigned to rider Sabina Akter"),
                    (Parcel.Status.OUT_FOR_DELIVERY, "Attempted delivery in Mirpur-11"),
                    (Parcel.Status.FAILED, "Receiver unreachable — reschedule requested"),
                ],
            },
        ]

        for sample in samples:
            sender = user_map[sample["sender"]]
            branch = branch_map[sample["branch"]]
            manager = user_map[sample["manager"]]
            deliveryman = user_map.get(sample["deliveryman"]) if sample["deliveryman"] else None
            receiver = user_map.get(sample["receiver"]) if sample["receiver"] else None

            parcel, created = Parcel.objects.update_or_create(
                tracking_number=sample["tracking_number"],
                defaults={
                    "sender": sender,
                    "customer": sender,
                    "branch": branch,
                    "manager": manager,
                    "deliveryman": deliveryman,
                    "receiver": receiver,
                    "recipient_name": sample["recipient_name"],
                    "recipient_phone": sample["recipient_phone"],
                    "recipient_address": sample["recipient_address"],
                    "recipient_area": sample["recipient_area"],
                    "recipient_landmark": sample["recipient_landmark"],
                    "status": sample["status"],
                    "cod_amount": sample["cod_amount"],
                    "delivery_charge": sample["delivery_charge"],
                    "weight_kg": sample["weight_kg"],
                    "product_type": sample["product_type"],
                    "description": sample["description"],
                    "declared_value": sample["declared_value"],
                    "is_deleted": False,
                },
            )

            parcel.events.all().delete()
            now = timezone.now()
            for idx, (status, note) in enumerate(sample["events"]):
                ParcelEvent.objects.create(
                    parcel=parcel,
                    status=status,
                    note=note,
                    created_by=manager,
                    created_at=now - timedelta(hours=18 - idx * 3),
                )

            if deliveryman and sample["status"] in {
                Parcel.Status.ASSIGNED,
                Parcel.Status.OUT_FOR_DELIVERY,
                Parcel.Status.DELIVERED,
                Parcel.Status.FAILED,
                Parcel.Status.IN_TRANSIT,
                Parcel.Status.RECEIVED_AT_HUB,
            }:
                assignment_status = ParcelAssignment.Status.ACCEPTED
                if sample["status"] == Parcel.Status.RECEIVED_AT_HUB:
                    assignment_status = ParcelAssignment.Status.PENDING
                ParcelAssignment.objects.update_or_create(
                    parcel=parcel,
                    defaults={
                        "deliveryman": deliveryman,
                        "status": assignment_status,
                        "reject_reason": "",
                    },
                )

            self.stdout.write(f"Parcel ready: {parcel.tracking_number}")

        self.stdout.write(self.style.SUCCESS("Bangladesh demo data seeded for Corvora."))
