# Plugin Architecture

## Purpose

DocScope needs extensibility without turning the core product into a collection of provider-specific branches. Plugins cover OCR/VLM adapters, validators, business-rule templates, exporters, and metric extensions.

## Extension Types

### Trace-Only Integration

No plugin is required. Customers send canonical trace payloads through `/api/v1/projects/{projectId}/traces`. This is the preferred integration path for MVP.

### Generic HTTP Adapter

Configurable adapter for providers that accept HTTP requests and return JSON. Configuration includes endpoint, authentication reference, request mapping, response mapping, timeout, retry policy, and redaction settings.

### Signed Adapter Plugin

Installed package that implements the OCR/VLM adapter SDK. Used when a provider requires custom request signing, binary formats, polling, or multi-step orchestration.

### Validator Plugin

Sandboxed package that receives a read-only evidence bundle and returns validation results. It cannot query the database, mutate artifacts, or call arbitrary networks.

### Business-Rule Integration

Audited integration for cross-document or external-system checks. These are not generic validator plugins because they may use credentials and external network calls.

## Plugin Manifest

Each plugin version declares:

- Plugin id and semantic version.
- Extension type.
- Required scopes.
- Configuration schema.
- Input and output schema versions.
- Resource limits.
- Network policy.
- Determinism statement.
- Test fixtures.
- Maintainer.

## Runtime Rules

- Plugins run outside the web process.
- Plugins receive bounded inputs and timeouts.
- Plugins write no domain tables directly.
- Plugin output is schema-validated before persistence.
- Plugin version id is recorded on every run, validation result, metric, or artifact it creates.
- Failed plugins are isolated from core ingestion and evaluation queues.

## No-Code-Change Claim

DocScope can support new OCR engines without core code changes only through trace ingestion, generic HTTP adapter configuration, or a plugin that already fits the SDK. SDK expansion is a platform change and must be reviewed through ADR.

## Security

Customer-supplied plugins are disabled by default in hosted production until sandboxing, package signing, dependency scanning, and tenant-level allowlists are implemented. MVP supports built-in validators, validator DSL rules, and trusted internal plugins only.
