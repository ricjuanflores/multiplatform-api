from __future__ import annotations

from typing import TYPE_CHECKING

from django.contrib.auth.backends import BaseBackend
from django.contrib.auth import get_user_model

from core.platform_rules import allows_inactive_login, merge_with_defaults

if TYPE_CHECKING:
    from django.http import HttpRequest

    from core.models import Platform

UserModel = get_user_model()


class PlatformAuthBackend(BaseBackend):
    """
    Authenticates :class:`~core.models.PlatformUser` with ``email``, ``password``, and ``platform``.

    ``django.contrib.auth.backends.ModelBackend`` remains for staff login by ``username``
    (e.g. Django admin). This backend returns ``None`` unless ``email`` and ``platform`` are given.
    """

    def authenticate(
        self,
        request: HttpRequest | None,
        email: str | None = None,
        password: str | None = None,
        platform: Platform | None = None,
        **kwargs,
    ):
        if email is None or password is None or platform is None:
            return None

        email = UserModel.objects.normalize_email(email)
        try:
            user = UserModel.objects.select_related("platform").get(
                email__iexact=email,
                platform=platform,
            )
        except UserModel.DoesNotExist:
            return None

        if not user.check_password(password):
            return None

        if not user.is_active:
            effective = merge_with_defaults(user.platform.rules)
            if not allows_inactive_login(effective):
                return None

        return user

    def get_user(self, user_id: int):
        try:
            return UserModel.objects.select_related("platform").get(pk=user_id)
        except UserModel.DoesNotExist:
            return None
