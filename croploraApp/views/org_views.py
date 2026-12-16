from typing import Dict, Type

from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response

from croploraApp.models import Address, Organizations, OrgUsers
from croploraApp.serializers.org_serializers import (
    OrgCreateUpdateSerializer,
    OrgRetrieveSerializer,
)
from croploraApp.utils.choicefields import AddressSourceChoice, OrgRolesTypeChoice
from croploraApp.utils.verification import onboarding_pending


class OrgViewset(viewsets.ModelViewSet):
    queryset = Organizations.objects.filter(is_deleted=False, is_active=True)
    serializer_class = OrgCreateUpdateSerializer
    http_method_names = ["get", "post", "put", "head", "options"]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    renderer_classes = [JSONRenderer]
    permission_classes = [IsAuthenticated]

    action_serializer_map: Dict[str, Type] = {
        "retrieve": OrgRetrieveSerializer,
        "create": OrgCreateUpdateSerializer,
        "update": OrgCreateUpdateSerializer,
    }

    def get_queryset(self):
        organization_id = getattr(self.request.user, "organization_id", None)
        if not organization_id:
            return self.queryset.none()

        queryset = self.queryset.filter(pk=organization_id)

        if self.action == "retrieve":
            company_address = (
                Address.objects.filter(
                    address_source=AddressSourceChoice.COMPANY,
                    is_deleted=False,
                    is_active=True,
                )
                .select_related("country", "state")
                .only(
                    "id",
                    "organization_id",
                    "address_line_1",
                    "address_line_2",
                    "postal_code",
                    "landmark",
                    "country",
                    "country__name",
                    "country__iso2",
                    "state",
                    "state__name",
                    "state__country",
                )
                .order_by("id")
            )
            return queryset.only(
                "id",
                "org_code",
                "name",
                "org_phone_number",
                "org_mobile_number",
                "website_url",
                "year_established",
                "social_media_links",
            ).prefetch_related(
                Prefetch(
                    "addresses",
                    queryset=company_address,
                    to_attr="company_addresses",
                )
            )

        return queryset

    def get_serializer_class(self):
        return self.action_serializer_map.get(self.action, self.serializer_class)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(
            instance,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    # @action(detail=False, methods=["PUT"], url_path="owner-details")
    # def owner_details(self, request, *args, **kwargs):
    #     owner = get_object_or_404(
    #         OrgUsers.objects.select_related(
    #             "address__country",
    #             "address__state",
    #             "organization",
    #             "org_role",
    #         ),
    #         user_id=request.user.pk,
    #         organization_id=request.user.organization_id,
    #         org_role__role_code=OrgRolesTypeChoice.OWNER,
    #         is_active=True,
    #         is_deleted=False,
    #     )
    #     serializer = self.get_serializer(owner, data=request.data, partial=True)
    #     serializer.is_valid(raise_exception=True)
    #     serializer.save()
    #     return Response(serializer.data, status=status.HTTP_200_OK)
