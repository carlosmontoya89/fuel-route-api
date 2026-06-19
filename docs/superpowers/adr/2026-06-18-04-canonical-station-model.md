# ADR 4: Keep one canonical row per OPIS ID

## Status
Accepted

## Context
The source CSV may contain duplicates and raw import history must be preserved.

## Decision
Store one canonical `FuelStation` row per OPIS ID and preserve raw import rows separately.

## Consequences
- Duplicate source rows remain auditable.
- Routing uses a single canonical station record.
- Import logic can update the canonical record without losing source provenance.

