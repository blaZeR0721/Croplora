import logging

from croploraApp.models import Address, OrgUsers, States
from croploraApp.serializers.common_serializers import \
    AddressCreateUpdateSerializer
from croploraApp.utils.choicefields import AddressSourceChoice
from croploraApp.utils.helpers import MAX_IMAGE_BYTES, process_profile_image
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

logger = logging.getLogger("croplora")


class OwnerAddressSerializer(AddressCreateUpdateSerializer):

    country = serializers.IntegerField(source="country_id", min_value=1, required=True)
    state = serializers.IntegerField(source="state_id", min_value=1, required=True)

    class Meta(AddressCreateUpdateSerializer.Meta):
        extra_kwargs = {
            **AddressCreateUpdateSerializer.Meta.extra_kwargs,
            "address_line_2": {"allow_blank": False, "allow_null": False},
            "postal_code": {"allow_blank": False, "allow_null": False},
            "landmark": {"allow_blank": False, "allow_null": False},
        }


class OwnerDetailsSerializer(serializers.ModelSerializer):
    address = OwnerAddressSerializer(required=False)
    profile_image = serializers.ImageField(
        required=False,
        allow_null=False,
        allow_empty_file=False,
    )

    class Meta:
        model = OrgUsers
        fields = ["phone_number", "address", "profile_image", "date_of_birth"]
        extra_kwargs = {
            "phone_number": {
                "allow_blank": False,
                "allow_null": False,
                "trim_whitespace": True,
            },
            "date_of_birth": {"allow_null": False},
        }

    @staticmethod
    def _get_owner_address(owner):
        address = owner.address
        if address is not None and address.address_source == AddressSourceChoice.OWNER:
            return address
        return None

    @staticmethod
    def _delete_file(storage, name):
        try:
            storage.delete(name)
        except Exception:
            logger.exception("Failed to delete file '%s' from storage.", name)

    def validate_date_of_birth(self, value):
        if value is not None and value > timezone.localdate():
            raise serializers.ValidationError("Date of birth cannot be in the future.")
        return value

    def validate_profile_image(self, upload):
        if upload.size > MAX_IMAGE_BYTES:
            raise serializers.ValidationError(
                f"Image must not exceed {MAX_IMAGE_BYTES // (1024 * 1024)} MB."
            )
        return process_profile_image(upload)

    def validate(self, attrs):
        if attrs.get("address") == {}:
            attrs.pop("address")

        if not attrs:
            raise serializers.ValidationError("At least one field must be provided.")

        address_data = attrs.get("address")
        stored = self._get_owner_address(self.instance)

        if stored is None and address_data:
            missing = {
                name: ["This field is required."]
                for name, field in self.fields["address"].fields.items()
                if field.required and field.source not in address_data
            }
            if missing:
                raise serializers.ValidationError({"address": missing})

        if address_data and (
            "country_id" in address_data or "state_id" in address_data
        ):
            country_id = address_data.get(
                "country_id", stored.country_id if stored else None
            )
            state_id = address_data.get("state_id", stored.state_id if stored else None)
            state_country_id = (
                States.objects.filter(pk=state_id)
                .values_list("country_id", flat=True)
                .first()
            )

            if state_country_id is None:
                raise serializers.ValidationError(
                    {"address": {"state": ["Invalid state."]}}
                )
            if state_country_id != country_id:
                raise serializers.ValidationError(
                    {
                        "address": {
                            "state": [
                                "The selected state does not belong to the "
                                "selected country."
                            ]
                        }
                    }
                )
        return attrs

    def _save_address(self, owner, address_data):
        address = self._get_owner_address(owner)

        if address is not None:
            for field, value in address_data.items():
                setattr(address, field, value)
            address.save(update_fields=[*address_data, "updated_at"])
            return False

        owner.address = Address.objects.create(
            organization_id=self.context["request"].user.organization_id,
            address_source=AddressSourceChoice.OWNER,
            **address_data,
        )
        return True

    def _save_owner(self, owner, validated_data, address_data):
        update_fields = [
            field
            for field in ("phone_number", "date_of_birth", "profile_image")
            if field in validated_data
        ]
        for field in update_fields:
            setattr(owner, field, validated_data[field])

        if address_data is not None and self._save_address(owner, address_data):
            update_fields.append("address")

        if update_fields:
            owner.save(update_fields=[*update_fields, "updated_at"])

    def update(self, instance, validated_data):
        address_data = validated_data.pop("address", None)
        new_image = validated_data.get("profile_image")
        storage = instance.profile_image.storage
        old_image_name = (
            instance.profile_image.name
            if new_image and instance.profile_image
            else None
        )

        try:
            with transaction.atomic():
                self._save_owner(instance, validated_data, address_data)

                if old_image_name and old_image_name != instance.profile_image.name:
                    transaction.on_commit(
                        lambda: self._delete_file(storage, old_image_name)
                    )
        except Exception:
            logger.exception(
                "Owner details update failed for org_user_id=%s.", instance.pk
            )
            if new_image is not None and instance.profile_image._committed:
                self._delete_file(storage, instance.profile_image.name)
            raise

        return instance
