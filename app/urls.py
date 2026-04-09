"""URL configuration for multiplatform-api."""

from django.urls import include, path

urlpatterns = [
    path("", include("core.urls")),
]
