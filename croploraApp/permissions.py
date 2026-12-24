from rest_framework.permissions import BasePermission

from croploraApp.models import UserRolePermission,Organizations
from croploraApp.utils.choicefields import OrgRolesTypeChoice
    
class ModuleActionPermission(BasePermission):
    """Checks the role's permission for a module action."""

    message = "You do not have permission to perform this action."

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if user.is_superadmin:
            return True

        module_code = getattr(view, "module_code", None)
        action_permissions = getattr(view, "action_permissions", {})
        permission = action_permissions.get(getattr(view, "action", None))

        if not user.org_role_id or not module_code or not permission:
            return False

        return UserRolePermission.objects.filter(
            org_role_id=user.org_role_id,
            feature_module__module_code=module_code,
            **{permission: True},
        ).exists()

class HasOrganizationAccess(BasePermission):
    """Checks that the object belongs to the user's organization."""

    message = "You do not have permission to access this organization's data."

    def has_object_permission(self, request, view, obj):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if user.is_superadmin:
            return True

        if not user.organization_id:
            return False

        if isinstance(obj, Organizations):
            return obj.pk == user.organization_id

        return getattr(obj, "organization_id", None) == user.organization_id

class CanCreateOrganization(BasePermission):
    message = "You do not have permission to create the organization."

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if user.is_superadmin:
            return True

        return bool(
            not user.organization_id
            and user.org_role_id
            and user.org_role.role_code == OrgRolesTypeChoice.OWNER
        )