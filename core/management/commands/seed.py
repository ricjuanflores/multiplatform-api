"""
Load repeatable demo data (development / demos).

Safe to run multiple times: uses get_or_create and skips existing rows.
Override password with ``SEED_DEFAULT_PASSWORD`` or ``--password``.
"""

from __future__ import annotations

import os
import uuid
from argparse import ArgumentParser
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.models import Device, Platform, PlatformUser
from core.platform_rules import RULE_ALLOW_INACTIVE_LOGIN, RULE_MAX_DEVICES


DEFAULT_PASSWORD = "secret"


class Command(BaseCommand):
    help = "Create demo platforms, users, and devices (idempotent)."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument(
            "--password",
            default=os.environ.get("SEED_DEFAULT_PASSWORD", DEFAULT_PASSWORD),
            help=f"Password for seeded users (default: env SEED_DEFAULT_PASSWORD or {DEFAULT_PASSWORD!r}).",
        )
        parser.add_argument(
            "--no-devices",
            action="store_true",
            help="Only create platforms and users, no devices.",
        )

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        password: str = options["password"]
        if not password:
            raise CommandError("Password must not be empty.")

        no_devices: bool = options["no_devices"]

        pa, pa_created = Platform.objects.get_or_create(
            slug="platform-a",
            defaults={
                "name": "Platform A (demo)",
                "rules": {
                    RULE_MAX_DEVICES: 5,
                    RULE_ALLOW_INACTIVE_LOGIN: True,
                },
            },
        )
        pb, pb_created = Platform.objects.get_or_create(
            slug="platform-b",
            defaults={
                "name": "Platform B (demo)",
                "rules": {
                    RULE_MAX_DEVICES: 100,
                    RULE_ALLOW_INACTIVE_LOGIN: True,
                },
            },
        )

        self.stdout.write(
            f"platform-a: {'created' if pa_created else 'exists'} (id={pa.pk})"
        )
        self.stdout.write(
            f"platform-b: {'created' if pb_created else 'exists'} (id={pb.pk})"
        )

        # Same email on two platforms (multi-tenant demo)
        seed_email = "alice@seed.local"
        alice_a, alice_a_new = self._ensure_user(pa, seed_email, password)
        alice_b, alice_b_new = self._ensure_user(pb, seed_email, password)
        self.stdout.write(
            f"User {seed_email!r} on platform-a: id={alice_a.pk} ({'new' if alice_a_new else 'existing'})"
        )
        self.stdout.write(
            f"User {seed_email!r} on platform-b: id={alice_b.pk} ({'new' if alice_b_new else 'existing'})"
        )

        bob_user, bob_new = self._ensure_user(pb, "bob@seed.local", password)
        self.stdout.write(
            f"User bob@seed.local on platform-b: id={bob_user.pk} ({'new' if bob_new else 'existing'})"
        )

        if no_devices:
            self.stdout.write(self.style.WARNING("Skipping devices (--no-devices)."))
            return

        self._ensure_device(
            alice_a,
            name="Alice laptop",
            ip="192.168.50.10",
            last_seen=timezone.now(),
        )
        self._ensure_device(
            alice_a,
            name="Alice phone",
            ip="10.0.0.2",
            last_seen=None,
        )
        self.stdout.write("Devices for alice@seed.local on platform-a: ensured 2 rows.")

    def _ensure_user(
        self, platform: Platform, email: str, password: str
    ) -> tuple[PlatformUser, bool]:
        user, created = PlatformUser.objects.get_or_create(
            platform=platform,
            email=email,
            defaults={"username": str(uuid.uuid4())},
        )
        if created:
            user.set_password(password)
            user.save()
        return user, created

    def _ensure_device(
        self,
        user: PlatformUser,
        *,
        name: str,
        ip: str,
        last_seen,
    ) -> None:
        Device.objects.get_or_create(
            user=user,
            name=name,
            defaults={
                "ip_address": ip,
                "is_active": True,
                "last_seen": last_seen,
            },
        )
