from __future__ import annotations

from typing import TYPE_CHECKING

from core.platform_rules import allows_inactive_login, merge_with_defaults

if TYPE_CHECKING:
    from django.contrib.auth.base_user import AbstractBaseUser


def jwt_user_authentication_rule(user: AbstractBaseUser | None) -> bool:
    """
    Allow inactive users only when the platform's effective rules permit it.

    SimpleJWT's default rule rejects any ``not user.is_active``; we align with
    :class:`~core.backends.PlatformAuthBackend` for platform-specific policy.
    """
    if user is None:
        return False
    if user.is_active:
        return True
    platform = getattr(user, "platform", None)
    if platform is None:
        return False
    effective = merge_with_defaults(platform.rules)
    return allows_inactive_login(effective)
