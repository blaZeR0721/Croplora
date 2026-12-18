from rest_framework.routers import DefaultRouter

from croploraApp.views.auth_views import AuthViewSet
from croploraApp.views.common_views import CountryViewSet, StateViewSet
from croploraApp.views.org_views import OrgViewset
from croploraApp.views.org_user_views import OrgUserViewset


router = DefaultRouter()

router.register(r"auth", AuthViewSet, basename="auth")
router.register(r"countries", CountryViewSet, basename="countries")
router.register(r"states", StateViewSet, basename="states")
router.register(r"organizations", OrgViewset, basename="organizations")
router.register(r"orgusers",OrgUserViewset,basename="orgusers")

urlpatterns = router.urls
