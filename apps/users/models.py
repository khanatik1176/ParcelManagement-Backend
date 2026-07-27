from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    role = models.ForeignKey(
        "roles.Role",
        on_delete=models.PROTECT,
        related_name="users",
        null=True,
        blank=True,
    )
    branch = models.ForeignKey(
        "branches.Branch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="members",
    )
    phone = models.CharField(max_length=32, blank=True)
    is_suspended = models.BooleanField(default=False)

    def __str__(self) -> str:
        role_code = self.role.code if self.role_id else "UNASSIGNED"
        return f"{self.username} ({role_code})"

    @property
    def role_code(self) -> str | None:
        return self.role.code if self.role_id else None
