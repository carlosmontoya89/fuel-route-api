import csv
from decimal import Decimal, InvalidOperation

from django.core.management.base import BaseCommand, CommandError

from fuel_route.models import FuelStation, FuelStationImportRow


def normalize_headers(row):
    return {str(k).strip().upper(): (v or "").strip() for k, v in row.items()}


def parse_decimal(value: str | None) -> Decimal:
    if value in (None, ""):
        raise InvalidOperation("missing decimal value")
    return Decimal(value)


class Command(BaseCommand):
    help = "Import fuel price rows from a CSV file."

    def add_arguments(self, parser):
        parser.add_argument("csv_path")

    def handle(self, *args, **options):
        csv_path = options["csv_path"]
        imported = duplicates = invalid_prices = skipped = active = 0

        with open(csv_path, newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                raw = normalize_headers(row)
                opis_id = raw.get("OPIS_ID")
                country = (raw.get("COUNTRY") or "US").upper()
                if not opis_id:
                    skipped += 1
                    continue
                try:
                    price = parse_decimal(raw.get("PRICE"))
                except (InvalidOperation, TypeError):
                    invalid_prices += 1
                    continue
                import_row = FuelStationImportRow.objects.create(
                    source_file=csv_path,
                    opis_id=opis_id,
                    raw_row=raw,
                    country_code=country,
                    is_active=country == "US",
                )
                station_defaults = {
                    "name": raw.get("NAME") or opis_id,
                    "address_line_1": raw.get("ADDRESS_1") or "",
                    "address_line_2": raw.get("ADDRESS_2") or "",
                    "city": raw.get("CITY") or "",
                    "state": raw.get("STATE") or "",
                    "postal_code": raw.get("ZIP") or raw.get("POSTAL_CODE") or "",
                    "country_code": country,
                    "fuel_price_per_gallon": price,
                    "is_active": country == "US",
                    "raw_payload": raw,
                    "import_row": import_row,
                }
                station, created = FuelStation.objects.update_or_create(opis_id=opis_id, defaults=station_defaults)
                if created:
                    imported += 1
                    if station.is_active:
                        active += 1
                else:
                    duplicates += 1
        self.stdout.write(
            self.style.SUCCESS(
                f"imported={imported} skipped={skipped} duplicates={duplicates} invalid_prices={invalid_prices} active={active}"
            )
        )
