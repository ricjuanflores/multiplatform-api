"""DRF permissions for multi-platform JWT access."""

from __future__ import annotations

from typing import Any

from rest_framework.permissions import BasePermission
from rest_framework.request import Request


class JWTPlatformMatchesUser(BasePermission):
    """
    If the access token includes ``platform_id``, it must match the authenticated
    user's platform (defense in depth alongside queryset scoping).
    """

    message = "Token platform does not match user account."

    def has_permission(self, request: Request, view: Any) -> bool:
        user = request.user
        if not user or not user.is_authenticated:
            return False
        token = getattr(request, "auth", None)
        if token is None:
            return True
        try:
            claim_pid = token["platform_id"]
        except (KeyError, TypeError):
            return True
        try:
            claim_pid = int(claim_pid)
        except (TypeError, ValueError):
            return False
        return claim_pid == user.platform_id
