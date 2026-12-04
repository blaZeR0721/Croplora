from django.db import models

class OrgRolesTypeChoice(models.TextChoices):
    OWNER  = "OWNER",  "Organization Owner"
    ADMIN  = "ADMIN",  "Admin"
    WORKER = "WORKER", "Worker"

class PlatRolesTypeChoice(models.TextChoices):
    NORMAL_USER = "NORMAL_USER","Normal User"
    SUPER_ADMIN = "SUPER_ADMIN", "Super Admin"
    
# class InvitationStatusChoice(models.TextChoices):
#     PENDING   = "PENDING",   "Pending"
#     ACCEPTED  = "ACCEPTED",  "Accepted"
#     EXPIRED   = "EXPIRED",   "Expired"
#     CANCELLED = "CANCELLED", "Cancelled"

class AddressSourceChoice(models.TextChoices):
    COMPANY = 'COMPANY', 'Company'
    ORG_USER = 'ORG_USER', 'Organization User'
    OWNER = 'OWNER', 'Owner'
    FARM = 'FARM', 'Farm'

