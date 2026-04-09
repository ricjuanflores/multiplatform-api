from __future__ import annotations

import uuid

from django.apps import apps
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import AbstractUser, UserManager
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.platform_rules import coerce_and_validate_rules


class Platform(models.Model):
    """
    Tenant metadata and configurable business rules (shared schema: one row per platform).
    """

    name = models.CharField(max_length=255)
    slug = models.SlugField(
        max_length=64,
        unique=True,
        help_text=_("Stable identifier for login and APIs (e.g. platform-a)."),
    )
    rules = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Platform-specific rules, e.g. max_devices, allow_inactive_login. "
            "Validated in application code so new keys do not require migrations."
        ),
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["slug"]

    def __str__(self) -> str:
        return self.name

    def clean(self) -> None:
        super().clean()
        try:
            self.rules = coerce_and_validate_rules(self.rules or {})
        except ValidationError as e:
            raise ValidationError({"rules": e.messages}) from e


class PlatformUserManager(UserManager):
    """
    Extends Django's user manager: every user row must reference a ``Platform``.
    API registration should pass ``username=str(uuid.uuid4())``; superusers may set a real username for admin.
    """

    def _create_user_object(self, username, email, password, **extra_fields):
        platform = extra_fields.pop("platform", None)
        if platform is None:
            raise ValueError("The platform must be set")
        if not username:
            username = str(uuid.uuid4())
        email = self.normalize_email(email)
        GlobalUserModel = apps.get_model(
            self.model._meta.app_label, self.model._meta.object_name
        )
        username = GlobalUserModel.normalize_username(username)
        user = self.model(username=username, email=email, platform=platform, **extra_fields)
        user.password = make_password(password)
        return user


class PlatformUser(AbstractUser):
    """
    One login identity per (platform, email): same email may exist on different platforms.

    ``username`` satisfies Django (unique); the business identifier within the tenant is ``email``.
    """

    platform = models.ForeignKey(
        Platform,
        on_delete=models.CASCADE,
        related_name="users",
    )
    email = models.EmailField(_("email address"))

    objects = PlatformUserManager()

    REQUIRED_FIELDS = ["email", "platform"]

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["platform", "email"],
                name="core_platformuser_platform_email_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=["platform", "email"]),
        ]

    def __str__(self) -> str:
        return f"{self.email} @ {self.platform.slug}"


class Device(models.Model):
    """
    Device bound to a single platform account; tenant is implied by ``user.platform_id``.
    """

    user = models.ForeignKey(
        PlatformUser,
        on_delete=models.CASCADE,
        related_name="devices",
    )
    name = models.CharField(max_length=255)
    ip_address = models.GenericIPAddressField()
    is_active = models.BooleanField(default=True)
    last_seen = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.user.platform.slug})"
