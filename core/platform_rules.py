"""
Documented schema for :attr:`~core.models.Platform.rules` (JSON).

We keep **constants** for known keys so serializers, validators, and device limits
all refer to the same strings. **Defaults** apply when a key is missing so business
logic does not scatter magic numbers. **Validation** runs on write (API/admin) so
bad types never reach the database.

Unknown keys may be stored for forward compatibility; only documented keys are
validated and coerced.
"""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError

# --- Keys (single source of truth for JSON property names) ---

RULE_MAX_DEVICES = "max_devices"
RULE_ALLOW_INACTIVE_LOGIN = "allow_inactive_login"

# All keys we know how to interpret today (extend as new rules are added).
KNOWN_RULE_KEYS: frozenset[str] = frozenset({RULE_MAX_DEVICES, RULE_ALLOW_INACTIVE_LOGIN})

# --- Defaults when a key is absent from ``Platform.rules`` ---

DEFAULT_MAX_DEVICES = 10
DEFAULT_ALLOW_INACTIVE_LOGIN = True

DEFAULT_RULES: dict[str, Any] = {
    RULE_MAX_DEVICES: DEFAULT_MAX_DEVICES,
    RULE_ALLOW_INACTIVE_LOGIN: DEFAULT_ALLOW_INACTIVE_LOGIN,
}


def merge_with_defaults(rules: dict[str, Any] | None) -> dict[str, Any]:
    """Return effective rules for runtime checks (defaults + stored overrides)."""
    merged: dict[str, Any] = {**DEFAULT_RULES}
    if rules:
        merged.update(rules)
    return merged


def coerce_and_validate_rules(rules: dict[str, Any] | None) -> dict[str, Any]:
    """
    Validate and coerce ``rules`` for persistence (API create/update Platform).

    - Known keys: enforce types and ranges.
    - Unknown keys: preserved as-is (future events / plugins).
    """
    if not rules:
        return {}

    out: dict[str, Any] = dict(rules)

    if RULE_MAX_DEVICES in out:
        v = out[RULE_MAX_DEVICES]
        if isinstance(v, bool):
            raise ValidationError({RULE_MAX_DEVICES: "Must be a positive integer."})
        if isinstance(v, int):
            coerced = v
        else:
            try:
                coerced = int(v)
            except (TypeError, ValueError) as exc:
                raise ValidationError(
                    {RULE_MAX_DEVICES: "Must be a positive integer."}
                ) from exc
        if coerced < 1:
            raise ValidationError({RULE_MAX_DEVICES: "Must be at least 1."})
        out[RULE_MAX_DEVICES] = coerced

    if RULE_ALLOW_INACTIVE_LOGIN in out:
        v = out[RULE_ALLOW_INACTIVE_LOGIN]
        if not isinstance(v, bool):
            if v in (0, 1, "0", "1", "true", "false", "True", "False"):
                out[RULE_ALLOW_INACTIVE_LOGIN] = str(v).lower() in ("1", "true")
            else:
                raise ValidationError(
                    {RULE_ALLOW_INACTIVE_LOGIN: "Must be a boolean."}
                )

    return out


def get_max_devices(effective_rules: dict[str, Any]) -> int:
    """Return the device cap from already-merged effective rules."""
    n = effective_rules.get(RULE_MAX_DEVICES, DEFAULT_MAX_DEVICES)
    return int(n) if isinstance(n, int) else int(n)


def allows_inactive_login(effective_rules: dict[str, Any]) -> bool:
    return bool(effective_rules.get(RULE_ALLOW_INACTIVE_LOGIN, DEFAULT_ALLOW_INACTIVE_LOGIN))
