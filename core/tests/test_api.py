"""API tests: auth, devices, JWT refresh, and tenant isolation."""

from __future__ import annotations

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from core.models import Device, Platform, PlatformUser


class MultiplatformApiTests(TestCase):
    def setUp(self) -> None:
        self.client = APIClient()
        self.platform_a = Platform.objects.create(
            name="Platform A",
            slug="platform-a",
            rules={"max_devices": 2},
        )
        self.platform_b = Platform.objects.create(
            name="Platform B",
            slug="platform-b",
            rules={"max_devices": 10},
        )

    def _register(self, email: str, password: str, platform_slug: str):
        return self.client.post(
            "/api/auth/register/",
            {
                "email": email,
                "password": password,
                "password_confirm": password,
                "platform": platform_slug,
            },
            format="json",
        )

    def _token(self, email: str, password: str, platform_slug: str):
        return self.client.post(
            "/api/auth/token/",
            {
                "email": email,
                "password": password,
                "platform": platform_slug,
            },
            format="json",
        )

    def test_register_duplicate_email_same_platform_returns_400(self) -> None:
        first = self._register("dup@example.com", "TestPass123!", "platform-a")
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        second = self._register("dup@example.com", "TestPass123!", "platform-a")
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", second.data)

    def test_register_same_email_different_platform_succeeds(self) -> None:
        r1 = self._register("shared-reg@example.com", "TestPass123!", "platform-a")
        r2 = self._register("shared-reg@example.com", "TestPass123!", "platform-b")
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r2.status_code, status.HTTP_201_CREATED)

    def test_register_then_list_devices_empty(self) -> None:
        r = self._register("u@example.com", "TestPass123!", "platform-a")
        self.assertEqual(r.status_code, status.HTTP_201_CREATED)

        tok = self._token("u@example.com", "TestPass123!", "platform-a")
        self.assertEqual(tok.status_code, status.HTTP_200_OK)
        access = tok.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        res = self.client.get("/api/devices/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, [])

    def test_create_device_and_max_devices(self) -> None:
        self._register("u2@example.com", "TestPass123!", "platform-a")
        tok = self._token("u2@example.com", "TestPass123!", "platform-a")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok.data['access']}")

        r1 = self.client.post(
            "/api/devices/",
            {
                "name": "Phone",
                "ip_address": "192.168.1.1",
                "is_active": True,
            },
            format="json",
        )
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED)

        r2 = self.client.post(
            "/api/devices/",
            {
                "name": "Tablet",
                "ip_address": "192.168.1.2",
                "is_active": True,
            },
            format="json",
        )
        self.assertEqual(r2.status_code, status.HTTP_201_CREATED)

        r3 = self.client.post(
            "/api/devices/",
            {
                "name": "Extra",
                "ip_address": "192.168.1.3",
                "is_active": True,
            },
            format="json",
        )
        self.assertEqual(r3.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", r3.data)

    def test_same_email_two_platforms_isolation(self) -> None:
        email = "shared@example.com"
        password = "TestPass123!"
        self._register(email, password, "platform-a")
        self._register(email, password, "platform-b")

        user_a = PlatformUser.objects.get(email=email, platform=self.platform_a)
        user_b = PlatformUser.objects.get(email=email, platform=self.platform_b)
        Device.objects.create(
            user=user_a,
            name="A-device",
            ip_address="10.0.0.1",
        )
        Device.objects.create(
            user=user_b,
            name="B-device",
            ip_address="10.0.0.2",
        )

        tok_a = self._token(email, password, "platform-a")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok_a.data['access']}")
        res_a = self.client.get("/api/devices/")
        self.assertEqual(len(res_a.data), 1)
        self.assertEqual(res_a.data[0]["name"], "A-device")

        tok_b = self._token(email, password, "platform-b")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok_b.data['access']}")
        res_b = self.client.get("/api/devices/")
        self.assertEqual(len(res_b.data), 1)
        self.assertEqual(res_b.data[0]["name"], "B-device")

    def test_devices_require_authentication(self) -> None:
        self.client.credentials()
        res = self.client.get("/api/devices/")
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_token_refresh(self) -> None:
        self._register("refresh@example.com", "TestPass123!", "platform-a")
        tok = self._token("refresh@example.com", "TestPass123!", "platform-a")
        self.assertEqual(tok.status_code, status.HTTP_200_OK)
        refresh = tok.data["refresh"]

        res = self.client.post(
            "/api/auth/token/refresh/",
            {"refresh": refresh},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("access", res.data)
