from rest_framework import serializers

from croploraApp.models import Address, Countries, States


class CountrySerializer(serializers.ModelSerializer):
    class Meta:
        model = Countries
        fields = ["id", "name", "iso2"]


class StateSerializer(serializers.ModelSerializer):
    class Meta:
        model = States
        fields = ["id", "name", "country"]


class AddressCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = [
            "address_line_1",
            "address_line_2",
            "country",
            "state",
            "postal_code",
            "landmark",
        ]
        extra_kwargs = {
            "address_line_1": {"required": True},
            "country": {"required": True},
            "state": {"required": True},
        }


class AddressRetrieveSerializer(serializers.ModelSerializer):
    country = CountrySerializer(read_only=True)
    state = StateSerializer(read_only=True)
    address_line_2 = serializers.SerializerMethodField()
    postal_code = serializers.SerializerMethodField()
    landmark = serializers.SerializerMethodField()

    class Meta:
        model = Address
        fields = [
            "address_line_1",
            "address_line_2",
            "country",
            "state",
            "postal_code",
            "landmark",
        ]
        read_only_fields = fields

    def get_address_line_2(self, obj):
        return obj.address_line_2 or None

    def get_postal_code(self, obj):
        return obj.postal_code or None

    def get_landmark(self, obj):
        return obj.landmark or None
