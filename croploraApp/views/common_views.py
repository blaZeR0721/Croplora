from rest_framework import mixins, viewsets
from rest_framework.permissions import IsAuthenticated

from croploraApp.models import Countries, States
from croploraApp.serializers.common_serializers import (
    CountrySerializer,
    StateSerializer,
)


class CountryViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = CountrySerializer
    queryset = Countries.objects.all().order_by("name")
    permission_classes = [IsAuthenticated]


class StateViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = StateSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = States.objects.only("id", "name", "country").order_by("name")

        country_id = self.request.query_params.get("country")

        if country_id:
            queryset = queryset.filter(country_id=country_id)

        return queryset
