"""URL routes for the routing API."""

from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health_check, name="health-check"),
    path("geocode/", views.geocode_places, name="geocode-places"),
    path("analyze-routes/", views.analyze_routes, name="analyze-routes"),
]
