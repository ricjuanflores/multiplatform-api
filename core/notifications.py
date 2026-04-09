"""
Dispatch notifications for domain events (registration, etc.).

Handlers stay small and swappable; the default implementation logs so the
requirement is met without extra infrastructure. New event types = new
``NotificationEvent`` values and subscribers.
"""

from __future__ import annotations

import logging
from enum import StrEnum
from typing import Any

logger = logging.getLogger(__name__)


class NotificationEvent(StrEnum):
    USER_REGISTERED_ON_PLATFORM = "user_registered_on_platform"


def notify(event: NotificationEvent, **payload: Any) -> None:
    """Entry point for all notifications; extend with Celery or webhooks later."""
    if event == NotificationEvent.USER_REGISTERED_ON_PLATFORM:
        _log_user_registered(**payload)
    else:
        logger.warning("No handler for event %s payload=%s", event, payload)


def _log_user_registered(
    *,
    email: str,
    platform_slug: str,
    user_id: int,
) -> None:
    logger.info(
        "[notification] User registered: email=%s platform=%s user_id=%s",
        email,
        platform_slug,
        user_id,
    )
