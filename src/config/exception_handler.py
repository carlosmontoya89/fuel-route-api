from __future__ import annotations

import logging

from rest_framework.views import exception_handler as drf_exception_handler

from fuel_route.application.route_service import FuelRoutePlanningError, FuelRouteUpstreamError


logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is None:
        return response

    if isinstance(exc, (FuelRoutePlanningError, FuelRouteUpstreamError)):
        request = context.get("request")
        view = context.get("view")
        level = logging.ERROR if response.status_code >= 500 else logging.WARNING
        logger.log(
            level,
            "api_exception",
            extra={
                "status_code": response.status_code,
                "path": getattr(request, "path", ""),
                "method": getattr(request, "method", ""),
                "view": view.__class__.__name__ if view else "",
                "exception_type": exc.__class__.__name__,
                "provider_status": getattr(exc, "provider_status", None),
                "provider_message": getattr(exc, "provider_message", None),
                "operation": getattr(exc, "operation", None),
                "error_code": getattr(exc, "error_code", None),
                "retryable": getattr(exc, "retryable", None),
            },
            exc_info=(exc.__class__, exc, exc.__traceback__),
        )

    return response
