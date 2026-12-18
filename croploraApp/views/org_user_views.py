from typing import Dict, Type

from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from croploraApp.serializers.org_user_serializers import OwnerDetailsSerializer
from croploraApp.models import OrgUsers

class OrgUserViewset(viewsets.ModelViewSet):
    queryset = OrgUsers.objects.filter(is_deleted=False, is_active=True)
    serializer_class = OwnerDetailsSerializer
    http_method_names = ["put", "head", "options"]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    renderer_classes = [JSONRenderer]
    permission_classes = [IsAuthenticated]

    action_serializer_map: Dict[str, Type] = {
        "ownner_details": OwnerDetailsSerializer
    }

    def get_queryset(self):
        return super().get_queryset()
        
    def get_serializer_class(self):
        return self.action_serializer_map.get(self.action, self.serializer_class)
    
    @action(
        detail=False,
        methods=["PUT"],
        url_path="owner-details",
        serializer_class=OwnerDetailsSerializer,
        parser_classes=[MultiPartParser, FormParser, JSONParser],
    )
    def owner_details(self, request, *args, **kwargs):
        owner = get_object_or_404(
            OrgUsers.objects.select_related("address"),
            user_id=request.user.pk,
            organization_id=request.user.organization_id,
            is_active=True,
            is_deleted=False,
        )
        serializer = self.get_serializer(owner, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)