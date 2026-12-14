from croploraApp.models import Address, Countries, States
from rest_framework import serializers


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = [
            "address_line_1",
            "address_line_2",
            "country",
            "state",
            "postal_code",
            "landmark"
        ]
        extra_kwargs = {
            "address_line_1": {"required": True},
            "country": {"required": True},
            "state": {"required": True},
        }

    def validate(self, attrs):
        country_changed = "country" in attrs
        state_changed = "state" in attrs

        if country_changed or state_changed:
            country = attrs.get(
                "country",
                self.instance.country if self.instance else None
            )

            state = attrs.get(
                "state",
                self.instance.state if self.instance else None
            )

            if country and state and state.country_id != country.id:
                raise serializers.ValidationError({
                    "state": "The selected state does not belong to the selected country."
                })

        return attrs


class CountrySerializer(serializers.ModelSerializer):
    class Meta:
        model = Countries
        fields = ["id", "name", "iso2"]


class StateSerializer(serializers.ModelSerializer):
    class Meta:
        model = States
        fields = ["id", "name", "country"]
