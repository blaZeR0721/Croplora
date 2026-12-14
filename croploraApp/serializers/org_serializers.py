import logging

import phonenumbers
from croploraApp.models import Address, Organizations, OrgRoles, OrgUsers
from croploraApp.serializers.common_serializers import AddressSerializer
from croploraApp.utils.choicefields import (AddressSourceChoice,
                                            OrgRolesTypeChoice)
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

logger = logging.getLogger("croplora")


class OwnerDetailsSerializer(serializers.ModelSerializer):
    address = AddressSerializer(required=True)
    profile_image = serializers.ImageField(
        required=True,
        allow_null=False,
        allow_empty_file=False,
    )

    class Meta:
        model = OrgUsers
        fields = ("phone_number", "address", "profile_image", "date_of_birth")
        extra_kwargs = {
            "phone_number": {
                "required": True,
                "allow_blank": False,
                "trim_whitespace": True,
            },
            "date_of_birth": {
                "required": False,
                "allow_null": True,
            },
        }

    def validate_date_of_birth(self, value):
        if value is not None and value > timezone.localdate():
            raise serializers.ValidationError("Date of birth cannot be in the future.")
        return value

    def validate(self, attrs):
        address_data = attrs.get("address")
        existing_address = self.instance.address if self.instance else None

        if address_data is None and existing_address is None:
            raise serializers.ValidationError(
                {
                    "address": "Address is required until owner address details are saved."
                }
            )

        if address_data is not None:
            if existing_address is None:
                missing_fields = {
                    field: "This field is required."
                    for field in ("address_line_1", "country", "state")
                    if field not in address_data
                }
                if missing_fields:
                    raise serializers.ValidationError({"address": missing_fields})

            country = address_data.get(
                "country",
                existing_address.country if existing_address else None,
            )
            state = address_data.get(
                "state",
                existing_address.state if existing_address else None,
            )

            if country is None:
                raise serializers.ValidationError(
                    {"address": {"country": "Country is required."}}
                )
            if state is None:
                raise serializers.ValidationError(
                    {"address": {"state": "State is required."}}
                )
            if state.country_id != country.id:
                raise serializers.ValidationError(
                    {
                        "address": {
                            "state": (
                                "The selected state does not belong to the "
                                "selected country."
                            )
                        }
                    }
                )
        else:
            country = existing_address.country

        phone_number = attrs.get("phone_number")
        if phone_number is not None:
            try:
                parsed_number = phonenumbers.parse(phone_number, country.iso2)
            except phonenumbers.NumberParseException:
                raise serializers.ValidationError(
                    {"phone_number": "Enter a valid phone number."}
                )

            if not phonenumbers.is_valid_number(parsed_number):
                raise serializers.ValidationError(
                    {"phone_number": "Enter a valid phone number."}
                )

            attrs["phone_number"] = phonenumbers.format_number(
                parsed_number,
                phonenumbers.PhoneNumberFormat.E164,
            )
        return attrs

    @transaction.atomic
    def update(self, instance, validated_data):
        address_data = validated_data.pop("address", None)
        old_profile_image_name = (
            instance.profile_image.name
            if "profile_image" in validated_data and instance.profile_image
            else None
        )
        profile_image_storage = instance.profile_image.storage
        update_fields = []
        for field in ("phone_number", "profile_image", "date_of_birth"):
            if field in validated_data:
                setattr(instance, field, validated_data[field])
                update_fields.append(field)

        if address_data is not None:
            address = instance.address
            if address is None:
                address = Address(
                    organization=instance.organization,
                    address_source=AddressSourceChoice.OWNER,
                )
                instance.address = address
                update_fields.append("address")

            for field, value in address_data.items():
                setattr(address, field, value)

            address.address_source = AddressSourceChoice.OWNER
            address.save()

        if update_fields:
            instance.save(update_fields=(*update_fields, "updated_at"))

        if (
            old_profile_image_name
            and old_profile_image_name != instance.profile_image.name
        ):
            transaction.on_commit(
                lambda: profile_image_storage.delete(old_profile_image_name)
            )

        return instance


class OrgCreateUpdateSerializer(serializers.ModelSerializer):
    address = AddressSerializer(write_only=True)

    class Meta:
        model = Organizations
        fields = [
            "name",
            "address",
            "org_phone_number",
            "org_mobile_number",
            "website_url",
            "social_media_links",
        ]

    def validate_name(self, value):
        value = value.strip()

        queryset = Organizations.objects.filter(name__iexact=value)
        if self.instance is not None:
            queryset = queryset.exclude(pk=self.instance.pk)

        if queryset.exists():
            raise serializers.ValidationError(
                "An organization with this name already exists."
            )
        return value

    @staticmethod
    def _get_company_address(org):
        address = getattr(org, "company_address", None)
        if address is not None:
            return address

        prefetched = getattr(org, "company_addresses", None)
        if prefetched is not None:
            return prefetched[0] if prefetched else None

        return (
            org.addresses.filter(address_source=AddressSourceChoice.COMPANY)
            .order_by("id")
            .first()
        )
    
    def to_representation(self, instance):
        data = super().to_representation(instance)
        address = self._get_company_address(instance)
        data["address"] = AddressSerializer(address).data if address else None
        return data

    def create(self, validated_data):
        address_data = validated_data.pop("address")
        user = self.context["request"].user

        with transaction.atomic():
            organization = Organizations.objects.create(**validated_data)

            address = Address.objects.create(
                organization=organization,
                address_source=AddressSourceChoice.COMPANY,
                **address_data,
            )

            owner_role = OrgRoles.objects.get(role_code=OrgRolesTypeChoice.OWNER)

            OrgUsers.objects.create(
                organization=organization,
                user=user,
                org_role=owner_role,
                name=user.get_full_name(),
            )

            organization.company_address = address
            user.organization = organization
            user.org_role = owner_role
            user.save(update_fields=("organization", "org_role"))

        return organization
