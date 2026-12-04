from django.core.management.base import BaseCommand

from croploraApp.models import OrgRoles, PlatformRoles
from croploraApp.views.utils.choicefields import (
    OrgRolesTypeChoice,
    PlatRolesTypeChoice,
)


class Command(BaseCommand):
    help = "Create default platform and organization roles"

    def handle(self, *args, **options):
        self.create_platform_roles()
        self.create_org_roles()

        self.stdout.write(
            self.style.SUCCESS("Default roles created successfully.")
        )

    def create_platform_roles(self):
        for choice in PlatRolesTypeChoice:
            PlatformRoles.objects.get_or_create(
                role_code=choice.value,
                defaults={
                    "role_name": choice.label,
                },
            )

    def create_org_roles(self):
        for choice in OrgRolesTypeChoice:
            OrgRoles.objects.get_or_create(
                role_code=choice.value,
                defaults={
                    "role_name": choice.label,
                },
            )