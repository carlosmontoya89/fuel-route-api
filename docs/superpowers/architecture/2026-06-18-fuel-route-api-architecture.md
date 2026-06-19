# Fuel Route API Architecture

## Request Flow
1. Validate the request payload.
2. Geocode the start and finish addresses using the location cache first.
3. Resolve or create a cached route from the start and finish coordinates.
4. Query PostGIS for active, geocoded stations near the route corridor.
5. Project the route and candidate stations into a metric CRS.
6. Run the greedy optimizer in-process.
7. Persist the result and return JSON plus GeoJSON.

## Cache Layers
- Location cache keyed by normalized query and provider.
- Route cache keyed by normalized coordinates and route options.
- Result storage keyed by a public UUID.

## Data Model Strategy
- One canonical `FuelStation` row per OPIS ID.
- Imported CSV rows are preserved in `FuelStationImportRow`.
- Route outputs are persisted in `FuelRouteResult` and `FuelRouteStop`.

## PostGIS Role
- Spatially filter candidate stations near a route corridor.
- Store station, route, and result geometry.

## Shapely and PyProj Role
- Convert route and station geometry into measurement-friendly coordinates.
- Compute mile markers and route-adjacent distances.

## Routing and Geocoding
- OpenRouteService is the default provider.
- Stations are geocoded ahead of time and never during route requests.
- Route requests make at most one routing call for uncached routes.

## Map Output Strategy
- GeoJSON is the initial backend map output.
- The response is ready for a future Leaflet/OpenStreetMap frontend.

