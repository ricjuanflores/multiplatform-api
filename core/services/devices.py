"""Device creation with platform ``max_devices`` enforcement."""

from __future__ import annotations

from django.db import transaction
from rest_framework import serializers

from core.models import Device, PlatformUser
from core.platform_rules import get_max_devices, merge_with_defaults


def create_device_for_user(
    user: PlatformUser,
    *,
    name: str,
    ip_address: str,
    is_active: bool = True,
    last_seen=None,
) -> Device:
    """
    Create a device after locking the user row and checking the effective cap.

    The lock serializes concurrent registrations for the same account so the
    count cannot race past ``max_devices``.
    """
    with transaction.atomic():
        PlatformUser.objects.select_for_update().get(pk=user.pk)
        effective = merge_with_defaults(user.platform.rules)
        cap = get_max_devices(effective)
        if Device.objects.filter(user=user).count() >= cap:
            raise serializers.ValidationError(
                {
                    "detail": (
                        f"Maximum number of devices ({cap}) reached for this platform."
                    )
                }
            )
        return Device.objects.create(
            user=user,
            name=name,
            ip_address=ip_address,
            is_active=is_active,
            last_seen=last_seen,
        )
