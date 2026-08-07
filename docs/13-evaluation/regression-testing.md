# Regression Testing

## Purpose

Regression testing prevents pipeline changes from silently reducing document AI quality.

## Regression Gates

Recommended initial gates:

- Normalized field accuracy must not drop more than 1 percentage point.
- Critical validation failure rate must not increase.
- Required field presence must not drop.
- Cost per successful document must not increase more than configured threshold.
- Latency p95 must remain within configured threshold.

## Severity

- Critical: release blocked.
- High: release requires owner approval.
- Medium: release allowed with follow-up issue.
- Low: informational.

## Comparison Baseline

Every evaluation compares a candidate pipeline version against a named baseline version on the same frozen dataset version, locked ground-truth set, and metric-definition version set.

## Failure Investigation

Regression results must link to:

- Affected documents.
- Changed fields.
- Validator failures.
- Pipeline versions.
- Prompt, schema, plugin, validator, business-rule, and metric-definition versions.
- AI-debugger analysis when available.

## Audit

Overrides require reason, owner, expiration date, and linked issue or report.
