"""DRF serializers for registration and JWT login (email + password + platform)."""

from __future__ import annotations

import uuid

from django.contrib.auth import authenticate
from django.contrib.auth.models import update_last_login
from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.settings import api_settings

from core.models import Device, Platform, PlatformUser
from core.notifications import NotificationEvent, notify
from core.services.devices import create_device_for_user


class RegisterSerializer(serializers.Serializer):
    """Create a :class:`~core.models.PlatformUser` for one platform (email unique per platform)."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True)
    platform = serializers.SlugRelatedField(
        slug_field="slug",
        queryset=Platform.objects.all(),
    )

    def validate(self, attrs: dict) -> dict:
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "Passwords do not match."}
            )
        platform: Platform = attrs["platform"]
        email = PlatformUser.objects.normalize_email(attrs["email"])
        if PlatformUser.objects.filter(platform=platform, email__iexact=email).exists():
            raise serializers.ValidationError(
                {
                    "email": (
                        "A user with this email is already registered on this platform."
                    )
                }
            )
        return attrs

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value

    def create(self, validated_data: dict) -> PlatformUser:
        validated_data.pop("password_confirm")
        platform: Platform = validated_data.pop("platform")
        email = validated_data["email"]
        password = validated_data["password"]
        try:
            user = PlatformUser.objects.create_user(
                str(uuid.uuid4()),
                email,
                password,
                platform=platform,
            )
        except IntegrityError as exc:
            raise serializers.ValidationError(
                {
                    "email": (
                        "A user with this email is already registered on this platform."
                    )
                }
            ) from exc
        notify(
            NotificationEvent.USER_REGISTERED_ON_PLATFORM,
            email=user.email,
            platform_slug=platform.slug,
            user_id=user.pk,
        )
        return user


class PlatformTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Body: ``email``, ``password``, ``platform`` (slug).

    Tokens include ``platform_id`` and ``platform_slug`` claims via :meth:`get_token`.
    """

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields.pop(PlatformUser.USERNAME_FIELD)
        self.fields["email"] = serializers.EmailField()
        self.fields["platform"] = serializers.SlugRelatedField(
            slug_field="slug",
            queryset=Platform.objects.all(),
        )

    def validate(self, attrs: dict) -> dict:
        request = self.context.get("request")
        platform: Platform = attrs["platform"]
        user = authenticate(
            request,
            email=attrs["email"],
            password=attrs["password"],
            platform=platform,
        )
        if user is None:
            raise AuthenticationFailed(
                self.error_messages["no_active_account"],
                "no_active_account",
            )
        if not api_settings.USER_AUTHENTICATION_RULE(user):
            raise AuthenticationFailed(
                self.error_messages["no_active_account"],
                "no_active_account",
            )
        self.user = user

        data: dict = {}
        refresh = self.get_token(self.user)
        data["refresh"] = str(refresh)
        data["access"] = str(refresh.access_token)

        if api_settings.UPDATE_LAST_LOGIN:
            update_last_login(request, self.user)

        return data

    @classmethod
    def get_token(cls, user: PlatformUser):
        token = super().get_token(user)
        token["platform_id"] = user.platform_id
        token["platform_slug"] = user.platform.slug
        return token


class DeviceSerializer(serializers.ModelSerializer):
    """List/create devices for the authenticated platform account."""

    class Meta:
        model = Device
        fields = (
            "id",
            "name",
            "ip_address",
            "is_active",
            "last_seen",
            "created_at",
        )
        read_only_fields = ("id", "created_at")

    def create(self, validated_data: dict) -> Device:
        user = self.context["request"].user
        return create_device_for_user(user, **validated_data)
