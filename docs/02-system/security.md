# Security

## Security Principles

DocScope handles sensitive documents. Security must be part of the product architecture, not an afterthought.

## Authentication

Initial authentication supports email/password or external identity provider integration. Enterprise roadmap includes SSO, SCIM, and enforced MFA.

API keys are separate from user sessions. They are scoped to project, environment, and capability such as trace ingestion, read-only reporting, or benchmark execution.

## Authorization

Use role-based access control:

- Owner: billing, project deletion, member management.
- Admin: project configuration, validators, datasets, reports.
- Engineer: traces, evaluations, debugging, integrations.
- Reviewer: document review, comments, labels.
- Viewer: read-only access to dashboards and reports.

## Data Protection

- Encrypt data at rest.
- Use TLS for all traffic.
- Store original documents in private object storage.
- Avoid logging raw text or page images.
- Support retention policies by project.
- Support redaction in reports.

## Tenant Isolation

Every query must be scoped by organization and project authorization. Background jobs must carry tenant context and verify access before reading artifacts.

Object-storage keys must include tenant-scoped prefixes, but authorization must not rely on path naming alone. Signed URLs must be short-lived and generated only after permission checks.

P04 implements this as an application-facing signed-access boundary: callers request access for an artifact identity, an authorization hook approves or denies the action, and only infrastructure storage code generates the object-storage URL. Storage credentials and raw object keys are never exposed through domain entities.

## Upload Security

- Enforce file type allowlists.
- Enforce file size and page count limits by plan.
- Calculate checksums before processing.
- Scan uploads for malware where deployment environment supports it.
- Render PDFs in a sandboxed process with CPU, memory, and timeout limits.
- Strip active content before previews or exports.

## Plugin Security

- Hosted production disables arbitrary customer code until sandboxing is proven.
- Trusted plugins must be signed and versioned.
- Plugin packages must be scanned before enablement.
- Plugins run outside the API process with CPU, memory, timeout, filesystem, and network restrictions.
- Validator plugins receive read-only evidence bundles and cannot access tenant credentials.

## Audit Trail

Record user actions for uploads, deletes, configuration changes, validator changes, report exports, comments, and review decisions.

## AI Safety

AI debugger prompts should include only the minimum required evidence. Outputs must be stored with model, prompt version, inputs, and citations.

Provider credentials are stored in a secret manager, never in project settings tables as plaintext. Customer-provided provider keys should be encrypted with envelope encryption and scoped to the owning organization.

Prompt inputs and model outputs are sensitive artifacts. They follow the same access-control, retention, redaction, and audit requirements as source documents.

## Audit Requirements

Audit logs must record login events, API key use, uploads, trace ingestion, report exports, validator changes, business-rule changes, role changes, data deletion, and AI-debugger executions.
