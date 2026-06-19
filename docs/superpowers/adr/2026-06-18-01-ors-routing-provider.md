# ADR 1: Use OpenRouteService for routing and geocoding

## Status
Accepted

## Context
The service needs a single provider that can geocode addresses and return route geometry.

## Decision
Use OpenRouteService as the default routing and geocoding provider.

## Consequences
- One integration surface for both routing and geocoding.
- Provider-specific failures are isolated behind small client wrappers.
- The implementation can mock the provider cleanly in tests.

