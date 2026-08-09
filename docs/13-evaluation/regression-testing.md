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

P11 implements deterministic regression policy evaluation, not automatic release blocking. A regression request must provide explicit policy rules with metric name, optional metric-definition ID, tolerance, severity, and metric direction or a metric definition whose configuration declares directionality. DocScope must return `not_evaluated` instead of guessing whether higher or lower values are better.

## Severity

- Critical: release blocked.
- High: release requires owner approval.
- Medium: release allowed with follow-up issue.
- Low: informational.

## Comparison Baseline

Every evaluation compares a candidate pipeline version against a named baseline version on the same frozen dataset version, locked ground-truth set, and metric-definition version set.

P11 regression comparison reuses the P10 compatibility result first. If runs differ in dataset version, ground-truth set, metric-definition version set, metric configuration, terminal status, or aggregate metric availability, the regression result is `not_comparable` and no regression delta is treated as actionable.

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
