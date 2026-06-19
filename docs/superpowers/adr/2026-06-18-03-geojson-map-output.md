# ADR 3: Use GeoJSON as the initial map output

## Status
Accepted

## Context
The first consumer of the route output is expected to be backend or GIS tooling.

## Decision
Return GeoJSON as the initial map payload.

## Consequences
- Easy integration with future map frontends.
- No separate rendering layer is required in the MVP.

