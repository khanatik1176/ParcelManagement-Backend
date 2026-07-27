from django.db import models


class Role(models.Model):
    class Code(models.TextChoices):
        SUPER_ADMIN = "SUPER_ADMIN", "SuperAdmin"
        MANAGER = "MANAGER", "Manager"
        CUSTOMER = "CUSTOMER", "Customer"
        DELIVERY_MAN = "DELIVERY_MAN", "DeliveryMan"
        RECEIVER = "RECEIVER", "Receiver"

    code = models.CharField(
        max_length=32,
        choices=Code.choices,
        unique=True,
    )
    name = models.CharField(max_length=64)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return self.name
