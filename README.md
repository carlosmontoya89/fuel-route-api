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

## Run In Docker

Use Docker Compose if you want the app and PostGIS running together.

1. Create a root `.env` file from `.env.example`.
2. Keep `DJANGO_DATABASE_HOST=db` for Docker Compose.
3. Keep `REDIS_URL=redis://redis:6379/0` for Docker Compose.
4. Set `ORS_API_KEY` if you want to geocode stations.
5. Start the stack.

```bash
cp .env.example .env
docker compose up --build
```

The app runs at `http://localhost:8000`, Redis runs on the `redis` service, and PostGIS runs on the `db` service inside the Compose network.

### Docker Environment Variables

These are the values expected by the containerized app:

```env
DJANGO_SECRET_KEY=change-me
DJANGO_DEBUG=true
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DJANGO_DATABASE_NAME=fuel_route_api
DJANGO_DATABASE_USER=postgres
DJANGO_DATABASE_PASSWORD=postgres
DJANGO_DATABASE_HOST=db
DJANGO_DATABASE_PORT=5432
ORS_API_KEY=your_openrouteservice_key
ORS_BASE_URL=https://api.openrouteservice.org
REDIS_URL=redis://redis:6379/0
DEFAULT_FUEL_MPG=10
DEFAULT_MAX_RANGE_MILES=500
```

### Docker Setup Steps

Run these commands from the repo root for first-time setup:

```bash
docker compose up -d db redis
docker compose run --rm web python manage.py migrate
docker compose run --rm web python manage.py import_fuel_prices fuel-prices-for-be-assessment.csv
docker compose run --rm web python manage.py geocode_fuel_stations
docker compose up --build
```

The geocoding command now queues background work in Redis. The `worker` service processes that queue automatically when you run `docker compose up`.

To watch the worker:

```bash
docker compose logs -f worker
```

If you need a clean restart:

```bash
docker compose down
docker compose up --build
```

### Reload The API Without Resetting Data

If you only changed application code and want to reload the API without touching the database, use:

```bash
docker compose restart web
```

If the change affects the image itself, rebuild only the web service:

```bash
docker compose up -d --build web
```

Do not run `docker compose down -v` unless you want to delete the database volume.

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
- `python manage.py geocode_fuel_stations` queues geocoding work for the background worker

## API

- `POST /api/v1/fuel-route/`
- `GET /api/v1/fuel-route/results/{uuid}/`
- `GET /api/v1/fuel-route/results/{uuid}.geojson`
- `GET /healthz`

## Postman

- Collection: `postman/fuel-route-api.postman_collection.json`
- Local environment: `postman/local.postman_environment.json`
- Docker environment: `postman/docker.postman_environment.json`

Import the collection and the environment that matches how you are running the app.

## Notes

- The service is US-only.
- Stations are geocoded ahead of time; route requests never geocode stations.
- Fuel assumptions default to 10 mpg and 500-mile range unless overridden.
- Route planning uses GeoJSON as the initial map payload.
- The default test settings use SQLite for fast host-side unit runs; integration tests use the Docker PostGIS database.
- Database settings in `.env.example` are split into `DJANGO_DATABASE_NAME`, `DJANGO_DATABASE_USER`, `DJANGO_DATABASE_PASSWORD`, `DJANGO_DATABASE_HOST`, and `DJANGO_DATABASE_PORT`.
