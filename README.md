# Fuel Route API

Django REST Framework service for planning a fuel-efficient route between two US locations using pre-geocoded stations, PostGIS filtering, cached routes, and a greedy stop optimizer.

## Quick Start

1. Create a virtual environment and install dependencies.
2. Copy `.env.example` to `.env` and adjust secrets.
3. Start PostGIS with Docker Compose.
4. Run database migrations.
5. Start the API with Django.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d db
python manage.py migrate
python manage.py runserver
```

## Verification

- Unit and API tests:

```bash
.venv/bin/python -m pytest -q
```

- PostGIS integration tests:

```bash
docker compose run --rm web env DJANGO_SETTINGS_MODULE=config.settings.dev pytest tests/integration -q
```

- Django system check:

```bash
DJANGO_SETTINGS_MODULE=config.settings.test .venv/bin/python manage.py check
```

## Core Commands

- `python manage.py import_fuel_prices path/to/fuel-prices.csv`
- `python manage.py geocode_fuel_stations`

## API

- `POST /api/v1/fuel-route/`
- `GET /api/v1/fuel-route/results/{uuid}/`
- `GET /api/v1/fuel-route/results/{uuid}.geojson`
- `GET /healthz`

## Notes

- The service is US-only.
- Stations are geocoded ahead of time; route requests never geocode stations.
- Fuel assumptions default to 10 mpg and 500-mile range unless overridden.
- Route planning uses GeoJSON as the initial map payload.
- The default test settings use SQLite for fast host-side unit runs; integration tests use the Docker PostGIS database.
- Database settings in `.env.example` are split into `DJANGO_DATABASE_NAME`, `DJANGO_DATABASE_USER`, `DJANGO_DATABASE_PASSWORD`, `DJANGO_DATABASE_HOST`, and `DJANGO_DATABASE_PORT`.
