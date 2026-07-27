from rest_framework.permissions import BasePermission

from apps.roles.models import Role


class HasRole(BasePermission):
    """Allow access when the authenticated user has one of `allowed_roles`."""

    allowed_roles: tuple[str, ...] = ()

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated and request.user.role_id):
            return False
        return request.user.role.code in self.allowed_roles


class IsSuperAdmin(HasRole):
    allowed_roles = (Role.Code.SUPER_ADMIN,)


class IsManager(HasRole):
    allowed_roles = (Role.Code.MANAGER,)


class IsCustomer(HasRole):
    allowed_roles = (Role.Code.CUSTOMER,)


class IsDeliveryMan(HasRole):
    allowed_roles = (Role.Code.DELIVERY_MAN,)


class IsReceiver(HasRole):
    allowed_roles = (Role.Code.RECEIVER,)


class IsManagerOrAbove(HasRole):
    allowed_roles = (Role.Code.SUPER_ADMIN, Role.Code.MANAGER)


# Backwards-compatible aliases
IsAdminRole = IsSuperAdmin
IsStaffRole = IsManagerOrAbove


def resolve_manager_branch(user):
    """Return the branch a manager operates in, or None."""
    if getattr(user, "branch_id", None):
        return user.branch
    managed = getattr(user, "managed_branches", None)
    if managed is not None:
        return managed.filter(status="ACTIVE").first() or managed.first()
    return None
