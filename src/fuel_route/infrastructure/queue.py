from __future__ import annotations

from django.conf import settings
from redis import Redis
from rq import Queue


def redis_connection() -> Redis:
    return Redis.from_url(settings.REDIS_URL)


def rq_queue(name: str = "default") -> Queue:
    return Queue(name, connection=redis_connection())


def enqueue_geocode_pending_stations(*, limit: int | None = None, retry_failed: bool = False):
    from fuel_route.application.geocoding_service import geocode_pending_stations

    return rq_queue().enqueue(geocode_pending_stations, limit=limit, retry_failed=retry_failed)
