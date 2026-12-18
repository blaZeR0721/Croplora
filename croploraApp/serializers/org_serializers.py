import logging

import phonenumbers
from croploraApp.models import Address, Organizations, OrgRoles, OrgUsers
from croploraApp.serializers.common_serializers import (
    AddressCreateUpdateSerializer, AddressRetrieveSerializer)
from croploraApp.utils.choicefields import (AddressSourceChoice,
                                            OrgRolesTypeChoice)
from django.db import transaction
from rest_framework import serializers

logger = logging.getLogger("croplora")


class OrgRetrieveSerializer(serializers.ModelSerializer):
    address = serializers.SerializerMethodField()

    class Meta:
        model = Organizations
        fields = [
            "id",
            "org_code",
            "name",
            "org_phone_number",
            "org_mobile_number",
            "website_url",
            "year_established",
            "social_media_links",
            "address",
        ]
        read_only_fields = fields

    def get_address(self, obj):
        addresses = getattr(obj, "company_addresses", None)
        return AddressRetrieveSerializer(addresses[0]).data if addresses else None


class OrgCreateUpdateSerializer(serializers.ModelSerializer):
    address = AddressCreateUpdateSerializer(write_only=True)

    class Meta:
        model = Organizations
        fields = [
            "id",
            "org_code",
            "name",
            "address",
            "org_phone_number",
            "org_mobile_number",
            "website_url",
            "social_media_links",
        ]
        read_only_fields = ["id", "org_code"]
        extra_kwargs = {
            "name": {"required": True},
        }

    @staticmethod
    def _get_company_address(org):
        address = getattr(org, "company_address", None)
        if address is not None:
            return address
        return org.addresses.filter(
            address_source=AddressSourceChoice.COMPANY,
            is_deleted=False,
            is_active=True,
        ).first()

    def validate_name(self, value):
        value = value.strip()

        queryset = Organizations.objects.filter(
            name__iexact=value,
            is_deleted=False,
            is_active=True,
        )
        if self.instance is not None:
            queryset = queryset.exclude(pk=self.instance.pk)

        if queryset.exists():
            raise serializers.ValidationError(
                "An organization with this name already exists."
            )
        return value

    def validate(self, attrs):
        address_data = attrs.get("address")

        if not address_data:
            return attrs

        country = address_data.get("country")
        state = address_data.get("state")

        if self.instance is not None:
            stored = self._get_company_address(self.instance)

            if stored is None:
                raise serializers.ValidationError(
                    {"address": {"detail": "Company address does not exist."}}
                )

            self.instance.company_address = (
                stored  # reused by update(), no second query
            )
            country = country or stored.country
            state = state or stored.state

        if country and state and state.country_id != country.id:
            raise serializers.ValidationError(
                {
                    "address": {
                        "state": [
                            "The selected state does not belong to the selected country."
                        ]
                    }
                }
            )

        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        address = self._get_company_address(instance)
        data["address"] = (
            AddressCreateUpdateSerializer(address).data if address else None
        )
        return data

    def create(self, validated_data):
        address_data = validated_data.pop("address")
        user = self.context["request"].user

        with transaction.atomic():
            try:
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

                user.organization = organization
                user.org_role = owner_role
                user.save(update_fields=("organization", "org_role"))

            except Exception:
                transaction.set_rollback(True)
                logger.exception("Organization creation failed for user_id=%s", user.pk)
                raise serializers.ValidationError(
                    {"error": "Unable to create organization. Please try again."}
                )

        organization.company_address = address
        return organization

    def update(self, instance, validated_data):
        address_data = validated_data.pop("address", None)

        with transaction.atomic():
            try:
                if validated_data:
                    for attr, value in validated_data.items():
                        setattr(instance, attr, value)
                    instance.save(update_fields=list(validated_data))

                if address_data:
                    address = self._get_company_address(
                        instance
                    )  # cached by validate()
                    for attr, value in address_data.items():
                        setattr(address, attr, value)
                    address.save(update_fields=list(address_data))

            except Exception:
                transaction.set_rollback(True)
                logger.exception(
                    "Organization update failed for organization_id=%s",
                    instance.pk,
                )
                raise serializers.ValidationError(
                    {"error": "Unable to update organization. Please try again."}
                )

        return instance
