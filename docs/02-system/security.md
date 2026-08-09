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

P13 verifies the sensitive MVP read paths with tenant/project tests. Artifact detail and signed-url access resolve by project scope; a request from another project cannot resolve the artifact identity and receives a not-found response rather than a cross-tenant URL. The current runtime has a local/test `AllowAllArtifactAccess` authorizer that only allows matching project scope. Full user/session/API-key authorization enforcement remains a post-MVP authentication phase and must replace the local/test authorizer before multi-tenant hosted production.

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

P13 persists audit-log records for signed artifact URL generation through the existing `audit_logs` table. Audit metadata includes the action, artifact resource id, organization/project scope, outcome, and current correlation id. Normal structured request logs are not treated as immutable audit logs.

## AI Safety

AI debugger prompts should include only the minimum required evidence. Outputs must be stored with model, prompt version, inputs, and citations.

Provider credentials are stored in a secret manager, never in project settings tables as plaintext. Customer-provided provider keys should be encrypted with envelope encryption and scoped to the owning organization.

Prompt inputs and model outputs are sensitive artifacts. They follow the same access-control, retention, redaction, and audit requirements as source documents.

P12 enforces project scope before evidence collection, builds bounded evidence packs, keeps document/OCR content as delimited untrusted evidence, rejects provider citations to unknown evidence refs by storing a failed non-grounded analysis, and returns `insufficient_evidence` when retained artifacts cannot support a diagnosis. P12 does not configure a real external provider or secret path; production provider enablement is part of hardening.

P13 adds runtime policy controls for external AI transmission. `DOCSCOPE_AI_EXTERNAL_PROVIDER_ENABLED=false` is the default. When enabled, startup configuration requires `DOCSCOPE_AI_PROVIDER_API_KEY` and bounded provider timeout settings. Optional AI provider readiness does not make the API unready unless `DOCSCOPE_AI_PROVIDER_REQUIRED_FOR_READINESS=true`.

## Runtime Security Controls

P13 adds request and deployment hardening controls:

- `X-Request-ID` is accepted when safe or generated server-side, returned to the caller, and attached to structured logs.
- API error responses use a stable `error.code`, safe message, and `correlation_id`; unhandled exceptions do not expose stack traces, SQL, internal paths, provider payloads, secrets, or document content.
- `X-Content-Type-Options`, `Referrer-Policy`, and `Cache-Control` are set by the API. HSTS is opt-in through `DOCSCOPE_SECURITY_ENABLE_HSTS` because TLS termination is expected at the reverse proxy or platform.
- Request bodies over `DOCSCOPE_REQUEST_MAX_BODY_BYTES` are rejected before route execution.
- In-process rate limiting can be enabled with `DOCSCOPE_RATE_LIMIT_ENABLED=true` and `DOCSCOPE_RATE_LIMIT_REQUESTS_PER_MINUTE`. This is a single-process limiter only; horizontally scaled production requires a shared limiter at the gateway or Redis layer.
- CORS origins and trusted hosts are explicit settings. Production rejects wildcard/local hosts, wildcard credentialed CORS, local database/object-storage endpoints, local object-storage credentials, DEBUG logging, and object-storage auto-create.

## Audit Requirements

Audit logs must record login events, API key use, uploads, trace ingestion, report exports, validator changes, business-rule changes, role changes, data deletion, and AI-debugger executions.

MVP audit coverage is intentionally narrower than the final requirement: P13 covers signed artifact URL generation. Remaining audit actions require the post-MVP authentication/API-key surface so actor and key identity can be recorded truthfully.
