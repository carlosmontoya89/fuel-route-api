from django.core.management.base import BaseCommand

from fuel_route.infrastructure.queue import enqueue_geocode_pending_stations


class Command(BaseCommand):
    help = "Queue geocoding jobs for missing stations."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=None)
        parser.add_argument("--retry-failed", action="store_true")

    def handle(self, *args, **options):
        job = enqueue_geocode_pending_stations(limit=options["limit"], retry_failed=options["retry_failed"])
        self.stdout.write(self.style.SUCCESS(f"queued={job.id}"))
