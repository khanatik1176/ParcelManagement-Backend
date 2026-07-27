from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from apps.parcels.models import Parcel
from apps.platform.services import dispatch_event, log_audit


@receiver(pre_save, sender=Parcel)
def parcel_capture_old_status(sender, instance: Parcel, **kwargs):
    if not instance.pk:
        instance._old_status = None
        return
    try:
        old = Parcel.objects.get(pk=instance.pk)
        instance._old_status = old.status
    except Parcel.DoesNotExist:
        instance._old_status = None


@receiver(post_save, sender=Parcel)
def parcel_status_notifications(sender, instance: Parcel, created, **kwargs):
    if created:
        target = instance.customer or instance.sender
        if target:
            dispatch_event(
                "PARCEL_CREATED",
                user=target,
                context={
                    "tracking_number": instance.tracking_number,
                    "status": instance.status,
                    "recipient_name": instance.recipient_name,
                },
            )
        log_audit(
            action="PARCEL_CREATED",
            summary=f"Parcel {instance.tracking_number} created",
            entity_type="Parcel",
            entity_id=instance.id,
            metadata={"tracking_number": instance.tracking_number},
        )
        return

    old = getattr(instance, "_old_status", None)
    if old and old != instance.status:
        target = instance.customer or instance.sender
        if target:
            dispatch_event(
                "PARCEL_STATUS_CHANGED",
                user=target,
                context={
                    "tracking_number": instance.tracking_number,
                    "status": instance.status,
                    "old_status": old,
                    "recipient_name": instance.recipient_name,
                },
            )
        if instance.receiver_id and instance.status in (
            Parcel.Status.OUT_FOR_DELIVERY,
            Parcel.Status.DELIVERED,
        ):
            dispatch_event(
                "RECEIVER_PARCEL_UPDATE",
                user=instance.receiver,
                context={
                    "tracking_number": instance.tracking_number,
                    "status": instance.status,
                },
            )
        if instance.status == Parcel.Status.DELIVERED:
            # Credit merchant wallet with COD for later settlement
            from decimal import Decimal

            from apps.platform.services import credit_wallet

            if instance.cod_amount and Decimal(instance.cod_amount) > 0:
                merchant = instance.customer or instance.sender
                credit_wallet(
                    merchant,
                    Decimal(instance.cod_amount),
                    reference=f"cod:{instance.tracking_number}",
                    note="COD credited on delivery",
                )
        log_audit(
            action="PARCEL_STATUS_CHANGED",
            summary=f"{instance.tracking_number}: {old} → {instance.status}",
            entity_type="Parcel",
            entity_id=instance.id,
            metadata={"old_status": old, "new_status": instance.status},
        )
