from __future__ import annotations

import shutil
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote_plus

from django.conf import settings
from django.db.models import Sum
from django.utils import timezone

from apps.customer_api.models import CustomerNotification
from apps.platform.models import (
    AuditLog,
    BackupJob,
    NotificationTemplate,
    PricingRule,
    SystemSettings,
    WalletLedger,
)
from apps.receiver_api.models import ReceiverNotification


def get_settings() -> SystemSettings:
    return SystemSettings.get_solo()


def wallet_balance(user) -> Decimal:
    last = WalletLedger.objects.filter(user=user).order_by("-created_at", "-id").first()
    return last.balance_after if last else Decimal("0")


def credit_wallet(user, amount: Decimal, reference: str = "", note: str = "") -> WalletLedger:
    amount = Decimal(amount)
    bal = wallet_balance(user) + amount
    return WalletLedger.objects.create(
        user=user,
        entry_type=WalletLedger.EntryType.CREDIT,
        amount=amount,
        balance_after=bal,
        reference=reference,
        note=note,
    )


def debit_wallet(user, amount: Decimal, reference: str = "", note: str = "") -> WalletLedger:
    amount = Decimal(amount)
    bal = wallet_balance(user) - amount
    return WalletLedger.objects.create(
        user=user,
        entry_type=WalletLedger.EntryType.DEBIT,
        amount=amount,
        balance_after=bal,
        reference=reference,
        note=note,
    )


def quote_delivery(
    *,
    weight_kg: Decimal | None = None,
    distance_km: Decimal | None = None,
    area: str = "",
    cod_amount: Decimal | None = None,
    express: bool = False,
) -> dict:
    weight_kg = Decimal(weight_kg or 0)
    distance_km = Decimal(distance_km or 0)
    cod_amount = Decimal(cod_amount or 0)
    rules = PricingRule.objects.filter(is_active=True).order_by("priority", "id")

    base = Decimal("0")
    weight_fee = Decimal("0")
    distance_fee = Decimal("0")
    area_fee = Decimal("0")
    cod_fee = Decimal("0")
    express_fee = Decimal("0")
    discount = Decimal("0")
    applied: list[str] = []

    for rule in rules:
        if rule.rule_type == PricingRule.RuleType.BASE:
            base += rule.amount
            applied.append(rule.name)
        elif rule.rule_type == PricingRule.RuleType.WEIGHT:
            if rule.min_weight_kg is not None and weight_kg < rule.min_weight_kg:
                continue
            if rule.max_weight_kg is not None and weight_kg > rule.max_weight_kg:
                continue
            weight_fee += rule.amount * weight_kg
            applied.append(rule.name)
        elif rule.rule_type == PricingRule.RuleType.DISTANCE:
            distance_fee += rule.amount * distance_km
            applied.append(rule.name)
        elif rule.rule_type == PricingRule.RuleType.AREA:
            if rule.area_name and area and rule.area_name.lower() == area.lower():
                area_fee += rule.amount
                applied.append(rule.name)
        elif rule.rule_type == PricingRule.RuleType.COD and cod_amount > 0:
            fee = rule.amount
            if rule.percent:
                fee += (cod_amount * rule.percent) / Decimal("100")
            cod_fee += fee
            applied.append(rule.name)
        elif rule.rule_type == PricingRule.RuleType.EXPRESS and express:
            express_fee += rule.amount
            if rule.percent:
                express_fee += ((base + weight_fee) * rule.percent) / Decimal("100")
            applied.append(rule.name)
        elif rule.rule_type == PricingRule.RuleType.DISCOUNT:
            d = rule.amount
            if rule.percent:
                d += ((base + weight_fee + distance_fee + area_fee) * rule.percent) / Decimal(
                    "100"
                )
            discount += d
            applied.append(rule.name)

    subtotal = base + weight_fee + distance_fee + area_fee + express_fee
    delivery_charge = max(Decimal("0"), subtotal - discount)
    total = delivery_charge + cod_fee

    return {
        "base": str(base),
        "weight_fee": str(weight_fee),
        "distance_fee": str(distance_fee),
        "area_fee": str(area_fee),
        "cod_fee": str(cod_fee),
        "express_fee": str(express_fee),
        "discount": str(discount),
        "delivery_charge": str(delivery_charge),
        "total": str(total),
        "applied_rules": applied,
    }


def log_audit(
    *,
    actor=None,
    action: str,
    summary: str,
    entity_type: str = "",
    entity_id: str = "",
    metadata: dict | None = None,
    ip_address=None,
):
    return AuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        summary=summary,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else "",
        metadata=metadata or {},
        ip_address=ip_address,
    )


def render_template(body: str, context: dict) -> str:
    result = body
    for key, value in context.items():
        result = result.replace(f"{{{{{key}}}}}", str(value))
    return result


def dispatch_event(event_key: str, *, user=None, context: dict | None = None):
    context = context or {}
    templates = NotificationTemplate.objects.filter(event_key=event_key, is_active=True)
    created = []
    for tpl in templates:
        subject = render_template(tpl.subject, context)
        body = render_template(tpl.body, context)
        if user is None:
            continue
        role_code = getattr(getattr(user, "role", None), "code", None)
        Model = ReceiverNotification if role_code == "RECEIVER" else CustomerNotification
        title = subject or event_key
        if tpl.channel != NotificationTemplate.Channel.IN_APP:
            title = f"[{tpl.channel}] {title}"
        created.append(Model.objects.create(user=user, title=title, body=body))
    return created


def build_maps_url(stops: list[dict]) -> str:
    if not stops:
        return "https://www.google.com/maps/dir/"
    destinations = [quote_plus(s.get("address") or s.get("area") or "") for s in stops]
    destinations = [d for d in destinations if d]
    if not destinations:
        return "https://www.google.com/maps/dir/"
    return "https://www.google.com/maps/dir/" + "/".join(destinations)


def run_backup(job: BackupJob) -> BackupJob:
    job.status = BackupJob.Status.RUNNING
    job.started_at = timezone.now()
    job.save(update_fields=["status", "started_at"])

    backup_dir = Path(settings.BASE_DIR) / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = timezone.now().strftime("%Y%m%d_%H%M%S")
    dest = backup_dir / f"db_backup_{stamp}.sqlite3"
    db_path = Path(settings.DATABASES["default"]["NAME"])

    try:
        if not db_path.exists():
            raise FileNotFoundError(f"Database not found: {db_path}")
        shutil.copy2(db_path, dest)
        job.file_path = str(dest.relative_to(settings.BASE_DIR))
        job.file_size = dest.stat().st_size
        job.status = BackupJob.Status.SUCCESS
        job.message = "Database backup completed."
    except Exception as exc:  # noqa: BLE001
        job.status = BackupJob.Status.FAILED
        job.message = str(exc)
    job.finished_at = timezone.now()
    job.save()
    return job


def earnings_for_deliveryman(user) -> dict:
    from apps.parcels.models import Parcel

    sys = get_settings()
    rate = Decimal(sys.deliveryman_commission_percent) / Decimal("100")
    parcels = Parcel.objects.filter(
        is_deleted=False, deliveryman=user, status=Parcel.Status.DELIVERED
    )
    now = timezone.now()
    today = timezone.localdate()
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)

    def sum_charge(qs):
        return qs.aggregate(total=Sum("delivery_charge"))["total"] or Decimal("0")

    daily_base = sum_charge(parcels.filter(updated_at__date=today))
    weekly_base = sum_charge(parcels.filter(updated_at__date__gte=week_start))
    monthly_base = sum_charge(parcels.filter(updated_at__date__gte=month_start))
    total_base = sum_charge(parcels)

    return {
        "daily": str(daily_base * rate),
        "weekly": str(weekly_base * rate),
        "monthly": str(monthly_base * rate),
        "commission": str(total_base * rate),
        "commission_rate": f"{sys.deliveryman_commission_percent}%",
        "gross_delivery_charges": str(total_base),
        "as_of": now.isoformat(),
    }
