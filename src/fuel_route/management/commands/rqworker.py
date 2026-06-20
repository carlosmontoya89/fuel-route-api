from rq import Queue, Worker

from django.core.management.base import BaseCommand

from fuel_route.infrastructure.queue import redis_connection


class Command(BaseCommand):
    help = "Run an RQ worker for queued background jobs."

    def add_arguments(self, parser):
        parser.add_argument("queues", nargs="*", default=["default"])

    def handle(self, *args, **options):
        connection = redis_connection()
        queue_names = options["queues"] or ["default"]
        queues = [Queue(name, connection=connection) for name in queue_names]
        worker = Worker(queues, connection=connection)
        worker.work()
