# Fuel Route API PRD

## Problem
Drivers planning long US road trips need a route plan that includes when and where to buy fuel so they can minimize spend without manually comparing every station along the path.

## Users
- Internal operators validating route-planning behavior.
- Future frontend or GIS consumers that need route geometry and stop data.

## Goals
- Return a route between two US locations.
- Reuse cached geocodes and cached routes.
- Produce a fuel-stop plan using a deterministic greedy optimizer.
- Persist route results for later retrieval.

## Non-Goals
- No live fuel-price lookup.
- No non-US routing support.
- No UI in this phase.
- No per-station routing API calls during request handling.

## Assumptions
- Inputs are US-only.
- Starting vehicle has a full tank.
- Default vehicle efficiency is 10 mpg.
- Default maximum range is 500 miles.
- Fuel prices come from the imported CSV only.
- Stations must be geocoded ahead of time.

## Success Criteria
- A valid request returns a persisted route result and stop list.
- A repeated request with the same inputs reuses the route cache.
- Station filtering happens through PostGIS before local geometry work.
- The initial map payload is GeoJSON.

## Acceptance Criteria
- `POST /api/v1/fuel-route/` accepts `start` and `finish`.
- `GET /api/v1/fuel-route/results/{uuid}/` returns the saved result.
- `GET /api/v1/fuel-route/results/{uuid}.geojson` returns the map payload.
- CSV import preserves raw rows and canonical station records.
- Geocoding and routing are isolated behind provider clients.

