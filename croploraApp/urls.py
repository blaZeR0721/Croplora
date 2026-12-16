from rest_framework.routers import DefaultRouter

from .views.auth_views import AuthViewSet
from .views.common_views import CountryViewSet, StateViewSet
from .views.org_views import OrgViewset

router = DefaultRouter()

router.register(r"auth", AuthViewSet, basename="auth")
router.register(r"countries", CountryViewSet, basename="countries")
router.register(r"states", StateViewSet, basename="states")
router.register(r"organizations", OrgViewset, basename="organizations")

urlpatterns = router.urls
