from django.urls import path

from . import views

urlpatterns = [
    path("", views.root),
    path("api/auth/register/", views.RegisterView.as_view(), name="auth-register"),
    path("api/auth/token/", views.PlatformTokenView.as_view(), name="auth-token"),
    path(
        "api/auth/token/refresh/",
        views.PlatformTokenRefreshView.as_view(),
        name="auth-token-refresh",
    ),
    path("api/devices/", views.DeviceListCreateView.as_view(), name="device-list"),
]
