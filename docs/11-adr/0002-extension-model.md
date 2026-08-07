# ADR 0002: Extension Model

## Status

Accepted.

## Context

Customers will need custom OCR integrations, validators, and business rules. Allowing arbitrary extension code inside core services would compromise reliability and security.

## Decision

DocScope supports three extension levels:

- Canonical trace ingestion requiring no plugin.
- Configuration-only adapters and validator DSL rules.
- Versioned, signed plugins running outside the web process with bounded inputs.

## Consequences

- Custom validators can be added without core changes only when they fit the DSL or plugin SDK.
- Privileged external lookups are business-rule integrations, not validator plugins.
- Plugin versions must be stored with every result they produce.
- Hosted customer plugins require sandboxing and package governance before general availability.
