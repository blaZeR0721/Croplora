from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import RegexValidator
from django.db import models

from croploraApp.utils.choicefields import (
    AddressSourceChoice,
    OrgRolesTypeChoice,
)
from croploraApp.utils.token_gen import (
    generateRandomCode,
    generateRandomNumericCode,
)


def org_user_profile_image_upload_location(instance, filename):
    return f"organizations/{instance.organization.org_code}/users/{instance.org_user_code}/profile/{filename}"


class BaseModel(models.Model):
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Countries(models.Model):
    id = models.BigAutoField(primary_key=True)
    iso2 = models.CharField(max_length=2, unique=True)
    iso3 = models.CharField(max_length=3, unique=True, blank=True, null=True)
    name = models.CharField(max_length=150, unique=True)

    class Meta:
        db_table = "countries"
        ordering = ["name"]
        verbose_name = "Country"
        verbose_name_plural = "Countries"

    def __str__(self):
        return self.name


class States(models.Model):
    id = models.BigAutoField(primary_key=True)
    country = models.ForeignKey(
        Countries,
        on_delete=models.DO_NOTHING,
        related_name="states",
    )
    code = models.CharField(max_length=10, blank=True, null=True)
    name = models.CharField(max_length=150)

    class Meta:
        db_table = "states"
        ordering = ["country__name", "name"]
        verbose_name = "State"
        verbose_name_plural = "States"
        unique_together = [
            ("country", "code"),
            ("country", "name"),
        ]

    def __str__(self):
        return f"{self.name}, {self.country.name}"


class Address(BaseModel):
    id = models.BigAutoField(primary_key=True)
    organization = models.ForeignKey(
        "Organizations",
        on_delete=models.CASCADE,
        related_name="addresses",
    )
    address_source = models.CharField(
        max_length=50,
        choices=AddressSourceChoice.choices,
        default=AddressSourceChoice.COMPANY,
    )
    country = models.ForeignKey(
        Countries,
        on_delete=models.PROTECT,
        related_name="addresses",
    )
    state = models.ForeignKey(
        States,
        on_delete=models.PROTECT,
        related_name="addresses",
    )
    address_line_1 = models.CharField(max_length=255)
    address_line_2 = models.CharField(max_length=255, blank=True, null=True)
    postal_code = models.CharField(max_length=20, blank=True, null=True)
    landmark = models.CharField(max_length=200, blank=True, null=True)

    class Meta:
        db_table = "addresses"
        verbose_name = "Address"
        verbose_name_plural = "Addresses"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization"],
                condition=models.Q(
                    address_source=AddressSourceChoice.COMPANY,
                    is_deleted=False,
                    is_active=True,
                ),
                name="unique_active_company_address_per_org",
            )
        ]

    def __str__(self):
        state = self.state.name if self.state else ""
        country = self.country.name if self.country else ""
        return f"{self.address_line_1}, {state}, {country}"


class OrgRoles(models.Model):
    id = models.BigAutoField(primary_key=True)
    role_name = models.CharField(max_length=50, unique=True)
    role_code = models.CharField(
        max_length=20,
        choices=OrgRolesTypeChoice.choices,
        unique=True,
    )
    role_description = models.TextField(blank=True, null=True)

    class Meta:
        db_table = "org_roles"
        verbose_name = "Org Role"
        verbose_name_plural = "Org Roles"
        ordering = ["role_name"]


class UserManager(BaseUserManager):
    def create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("The Email must be set")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save()
        return user

    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self.create_user(email, password, **extra_fields)


class Users(AbstractUser):

    username = None
    user_code = models.CharField(
        max_length=15,
        unique=True,
        editable=False,
        help_text="Auto-generated e.g. USR1A2B3C4D",
    )
    email = models.EmailField(unique=True)
    organization = models.ForeignKey(
        "Organizations",
        on_delete=models.DO_NOTHING,
        related_name="users",
        blank=True,
        null=True,
    )
    org_role = models.ForeignKey(
        OrgRoles,
        on_delete=models.RESTRICT,
        related_name="users",
        blank=True,
        null=True,
    )
    is_verified = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    class Meta:
        db_table = "users"
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ["-date_joined"]

    def __str__(self):
        role = self.org_role.role_name if self.org_role else "No Role"
        return f"{self.email} ({role})"

    def save(self, *args, **kwargs):
        if not self.pk:
            self.user_code = "USR" + generateRandomCode(8).upper()
            while Users.objects.filter(user_code=self.user_code).exists():
                self.user_code = "USR" + generateRandomCode(8).upper()
        super().save(*args, **kwargs)

    @property
    def is_org_owner(self):
        if self.org_role:
            return self.org_role.role_code == OrgRolesTypeChoice.OWNER
        return False


class Organizations(BaseModel):
    id = models.BigAutoField(primary_key=True)
    org_code = models.CharField(max_length=20)
    name = models.CharField(max_length=200)
    org_phone_number = models.CharField(
        max_length=25,
        blank=True,
        null=True,
        validators=[
            RegexValidator(
                r"^[0-9+\-(). ]+$",
                "Only numeric characters and phone symbols are allowed.",
            )
        ],
    )
    org_mobile_number = models.CharField(
        max_length=25,
        blank=True,
        null=True,
        validators=[
            RegexValidator(
                r"^[0-9+\-(). ]+$",
                "Only numeric characters and phone symbols are allowed.",
            )
        ],
    )
    website_url = models.URLField(max_length=600, blank=True, null=True)
    year_established = models.IntegerField(blank=True, null=True)
    social_media_links = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = "organizations"
        verbose_name = "Organization"
        verbose_name_plural = "Organizations"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.org_code})"

    def save(self, *args, **kwargs):
        if not self.pk:
            self.org_code = "ORG" + str(generateRandomNumericCode(5)).zfill(5)
            while Organizations.objects.filter(org_code=self.org_code).exists():
                self.org_code = "ORG" + str(generateRandomNumericCode(5)).zfill(5)
        super().save(*args, **kwargs)


class OrgUsers(BaseModel):
    id = models.BigAutoField(primary_key=True)
    org_user_code = models.CharField(max_length=25)
    name = models.CharField(max_length=25)
    organization = models.ForeignKey(
        Organizations,
        on_delete=models.CASCADE,
        related_name="org_users",
    )
    address = models.ForeignKey(
        Address,
        on_delete=models.SET_NULL,
        related_name="employee",
        blank=True,
        null=True,
    )
    org_role = models.ForeignKey(
        "OrgRoles",
        on_delete=models.SET_NULL,
        related_name="org_users",
        blank=True,
        null=True,
    )
    user = models.OneToOneField(
        "Users",
        on_delete=models.CASCADE,
        related_name="org_user",
    )
    phone_number = models.CharField(
        max_length=25,
        blank=True,
        null=True,
        validators=[
            RegexValidator(
                r"^[0-9+\-(). ]+$",
                "Only numeric characters and phone symbols are allowed.",
            )
        ],
    )
    profile_image = models.ImageField(
        upload_to=org_user_profile_image_upload_location,
        blank=True,
        null=True,
    )
    date_of_birth = models.DateField(blank=True, null=True)

    class Meta:
        db_table = "org_users"
        verbose_name = "Org User"
        verbose_name_plural = "Org Users"
        ordering = ["organization"]

    def __str__(self):
        return f"{self.user.email} ({self.org_user_code})"

    def save(self, *args, **kwargs):
        if not self.pk:
            self.org_user_code = "EMP" + generateRandomCode(6).upper()
            while OrgUsers.objects.filter(org_user_code=self.org_user_code).exists():
                self.org_user_code = "EMP" + generateRandomCode(6).upper()
        super().save(*args, **kwargs)

class FeatureModule(models.Model):
    id = models.BigAutoField(primary_key=True)
    module_name = models.CharField(max_length=100,blank=False,null=False)
    module_code = models.CharField(max_length=25, unique=True)
    module_description = models.TextField(blank=True, null=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        managed = True
        db_table = "feature_modules"
        verbose_name = "Feature Module"
        verbose_name_plural = "Feature Modules"
        ordering = ['display_order', 'module_name']

    def __str__(self):
        return self.module_name
    
class UserRolePermission(models.Model):
    id = models.BigAutoField(primary_key=True)
    org_role = models.ForeignKey(
        OrgRoles, on_delete=models.PROTECT, related_name='permissions'
    )
    feature_module = models.ForeignKey(
        FeatureModule,
        on_delete=models.PROTECT,
        related_name='role_permissions'
    )
    
    can_view = models.BooleanField(default=False)
    can_create = models.BooleanField(default=False)
    can_edit = models.BooleanField(default=False)
    can_delete = models.BooleanField(default=False)

    class Meta:
        managed = True
        db_table = "user_role_permissions"
        verbose_name = "User Role Permission"
        verbose_name_plural = "User Role Permissions"
        constraints = [
        models.UniqueConstraint(
            fields=["org_role", "feature_module"],
            name="uniq_permission_role_module",
        )
        ]
        ordering = ['org_role', 'feature_module']

    def __str__(self):
        return f"{self.org_role} - {self.feature_module.module_name}"
    
# class Invitation(GenericModel):
#     id = models.BigAutoField(primary_key=True)
#     organization = models.ForeignKey(
#         "Organization",
#         on_delete=models.CASCADE,
#         related_name="invitations",
#     )
#     invited_by = models.ForeignKey(
#         User,
#         on_delete=models.SET_NULL,
#         null=True,
#         related_name="invitations_sent",
#     )
#     email = models.EmailField()
#     org_role = models.ForeignKey(
#         OrgRole,
#         on_delete=models.PROTECT,
#         related_name="invitations",
#         help_text="Role that will be assigned to the user on accepting",
#     )
#     token = models.CharField(
#         max_length=64,
#         unique=True,
#         editable=False,
#         help_text="Sent in the invite link",
#     )
#     status = models.CharField(
#         max_length=20,
#         choices=InvitationStatusChoice.choices,
#         default=InvitationStatusChoice.PENDING,
#     )
#     expires_at = models.DateTimeField()
#     accepted_at = models.DateTimeField(blank=True, null=True)
#     accepted_by = models.ForeignKey(
#         User,
#         on_delete=models.SET_NULL,
#         null=True,
#         blank=True,
#         related_name="invitations_accepted",
#     )

#     class Meta:
#         db_table = "invitations"
#         verbose_name = "Invitation"
#         verbose_name_plural = "Invitations"
#         ordering = ["-created_at"]

#     def __str__(self):
#         return f"Invite → {self.email} ({self.organization.name}, {self.status})"

#     def save(self, *args, **kwargs):
#         with transaction.atomic():
#             organization_model = self._meta.get_field(
#                 "organization"
#             ).remote_field.model
#             organization_model.objects.select_for_update().get(
#                 pk=self.organization_id
#             )

#             if self.status == InvitationStatusChoice.PENDING:
#                 if (
#                     Invitation.objects.filter(
#                         organization=self.organization,
#                         email=self.email,
#                         status=InvitationStatusChoice.PENDING,
#                     )
#                     .exclude(pk=self.pk)
#                     .exists()
#                 ):
#                     raise ValidationError(
#                         "A pending invitation already exists for this email in this organization."
#                     )

#             if not self.pk and not self.token:
#                 while True:
#                     self.token = generateRandomCode(32)
#                     try:
#                         super().save(*args, **kwargs)
#                         return
#                     except IntegrityError:
#                         continue

#             super().save(*args, **kwargs)

#     def is_valid(self):
#         return (
#             self.status == InvitationStatusChoice.PENDING
#             and timezone.now() < self.expires_at
#         )
