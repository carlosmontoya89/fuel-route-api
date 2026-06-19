from django.urls import path

from .views import FuelRouteAPIView, FuelRouteResultDetailAPIView, FuelRouteResultGeoJSONAPIView

urlpatterns = [
    path("fuel-route/", FuelRouteAPIView.as_view()),
    path("fuel-route/results/<uuid:result_id>/", FuelRouteResultDetailAPIView.as_view()),
    path("fuel-route/results/<uuid:result_id>.geojson", FuelRouteResultGeoJSONAPIView.as_view()),
]

