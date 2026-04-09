from rest_framework import generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from core.models import Device
from core.permissions import JWTPlatformMatchesUser
from core.serializers import DeviceSerializer, PlatformTokenObtainPairSerializer, RegisterSerializer


@api_view(["GET"])
@permission_classes([AllowAny])
def root(_request):
    return Response({"message": "Hello world "})


class RegisterView(generics.CreateAPIView):
    """Public registration for the current platform (slug in body)."""

    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    authentication_classes: list = []


class PlatformTokenView(TokenObtainPairView):
    """JWT pair; body uses email + password + platform slug (not username)."""

    serializer_class = PlatformTokenObtainPairSerializer
    permission_classes = [AllowAny]
    authentication_classes: list = []


class PlatformTokenRefreshView(TokenRefreshView):
    """Return a new access token (claims copied from refresh, including platform)."""

    permission_classes = [AllowAny]
    authentication_classes: list = []


class DeviceListCreateView(generics.ListCreateAPIView):
    """List or register devices for the current user and platform (from JWT)."""

    serializer_class = DeviceSerializer
    permission_classes = [IsAuthenticated, JWTPlatformMatchesUser]

    def get_queryset(self):
        return Device.objects.filter(user=self.request.user).select_related(
            "user",
            "user__platform",
        )
