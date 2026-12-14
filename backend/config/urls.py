"""URL configuration for Spotter Weather-Aware Truck Routing."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import TemplateView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("routing.urls")),
]

# When frontend/dist exists (e.g. Docker/Render unified build), serve the React SPA.
if (settings.BASE_DIR.parent / "frontend" / "dist" / "index.html").exists():
    urlpatterns += [
        re_path(
            r"^(?!api/|admin/|static/|assets/).*$",
            TemplateView.as_view(template_name="index.html"),
        ),
    ]
