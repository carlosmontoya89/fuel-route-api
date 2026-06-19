from __future__ import annotations

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from fuel_route.api.serializers import FuelRouteRequestSerializer, FuelRouteResponseSerializer, build_fuel_route_response_payload
from fuel_route.application.route_service import FuelRoutePlanningError, build_route_result
from fuel_route.models import FuelRouteResult


class FuelRouteAPIView(APIView):
    def post(self, request):
        serializer = FuelRouteRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = build_route_result(
                start=serializer.validated_data["start"],
                finish=serializer.validated_data["finish"],
                mpg=serializer.validated_data["mpg"],
                max_range_miles=serializer.validated_data["max_range_miles"],
                route_profile=serializer.validated_data["route_profile"],
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        except (FuelRoutePlanningError, RuntimeError, LookupError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        payload = build_fuel_route_response_payload(result)
        response_serializer = FuelRouteResponseSerializer(payload)
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class FuelRouteResultDetailAPIView(APIView):
    def get(self, request, result_id):
        result = get_object_or_404(FuelRouteResult.objects.select_related("route_cache"), public_id=result_id)
        payload = build_fuel_route_response_payload(result)
        return Response(FuelRouteResponseSerializer(payload).data)


class FuelRouteResultGeoJSONAPIView(APIView):
    def get(self, request, result_id):
        result = get_object_or_404(FuelRouteResult, public_id=result_id)
        return JsonResponse(result.route_geojson, safe=False)
