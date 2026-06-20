from __future__ import annotations

from io import StringIO
from types import SimpleNamespace

from django.core.management import call_command

from fuel_route.management.commands import geocode_fuel_stations as geocode_cmd
from fuel_route.management.commands import import_fuel_prices as import_cmd
from fuel_route.management.commands import rqworker as rqworker_cmd


def test_import_command_tracks_assessment_csv_headers(tmp_path, monkeypatch):
    csv_path = tmp_path / "fuel.csv"
    csv_path.write_text(
        "\n".join(
            [
                "OPIS Truckstop ID,Truckstop Name,Address,City,State,Rack ID,Retail Price",
                '7,WOODSHED OF BIG CABIN,"I-44, EXIT 283 & US-69",Big Cabin,OK,307,3.00733333',
                '7,WOODSHED OF BIG CABIN DUP,"I-44, EXIT 283 & US-69",Big Cabin,OK,307,3.10733333',
                '9,KWIK TRIP #796,"I-94, EXIT 143 & US-12 & SR-21",Tomah,WI,420,3.28733333',
                '20,PILOT TRAVEL CENTER #1243,"I-8, EXIT 119 & SR-85",Gila Bend,AZ,930,not-a-number',
                ',MISSING ID,"I-8, EXIT 119 & SR-85",Gila Bend,AZ,930,3.899',
            ]
        ),
        encoding="utf-8",
    )

    import_rows = {}
    station_records = {}

    def import_row_update_or_create(*, source_file, opis_id, defaults):
        key = (source_file, opis_id)
        created = key not in import_rows
        payload = {"source_file": source_file, "opis_id": opis_id, **defaults}
        import_rows[key] = SimpleNamespace(**payload)
        return import_rows[key], created

    def station_update_or_create(*, opis_id, defaults):
        created = opis_id not in station_records
        payload = dict(defaults)
        station = SimpleNamespace(opis_id=opis_id, **payload)
        station_records[opis_id] = station
        return station, created

    monkeypatch.setattr(import_cmd.FuelStationImportRow, "objects", SimpleNamespace(update_or_create=import_row_update_or_create), raising=False)
    monkeypatch.setattr(import_cmd.FuelStation, "objects", SimpleNamespace(update_or_create=station_update_or_create), raising=False)

    out = StringIO()
    call_command("import_fuel_prices", str(csv_path), stdout=out)

    assert "imported=2" in out.getvalue()
    assert "duplicates=1" in out.getvalue()
    assert "invalid_prices=1" in out.getvalue()
    assert "skipped=1" in out.getvalue()
    assert station_records["7"].is_active is True
    assert station_records["9"].is_active is True
    assert len(import_rows) == 2


def test_geocode_command_enqueues_background_job(monkeypatch):
    captured = {}

    def fake_enqueue_geocode_pending_stations(*, limit, retry_failed):
        captured["limit"] = limit
        captured["retry_failed"] = retry_failed
        return SimpleNamespace(id="job-123")

    monkeypatch.setattr(geocode_cmd, "enqueue_geocode_pending_stations", fake_enqueue_geocode_pending_stations)

    out = StringIO()
    call_command("geocode_fuel_stations", limit=5, retry_failed=True, stdout=out)

    assert captured == {"limit": 5, "retry_failed": True}
    assert "queued=job-123" in out.getvalue()


def test_rqworker_command_starts_worker(monkeypatch):
    captured = {}

    class FakeQueue:
        def __init__(self, name, connection):
            self.name = name
            self.connection = connection

    class FakeWorker:
        def __init__(self, queues, connection):
            captured["queues"] = queues
            captured["connection"] = connection

        def work(self):
            captured["worked"] = True

    monkeypatch.setattr(rqworker_cmd, "redis_connection", lambda: "redis-connection")
    monkeypatch.setattr(rqworker_cmd, "Queue", FakeQueue)
    monkeypatch.setattr(rqworker_cmd, "Worker", FakeWorker)

    call_command("rqworker")

    assert captured["worked"] is True
    assert [queue.name for queue in captured["queues"]] == ["default"]
    assert captured["connection"] == "redis-connection"
