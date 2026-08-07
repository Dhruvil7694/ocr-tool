# Feature: Business Rules

## Purpose

Business rules encode customer-specific expectations that go beyond generic validation.

## Examples

- Invoice total must equal purchase-order approved amount within tolerance.
- Bank statement opening balance plus credits minus debits must equal closing balance.
- Contract must include signature, effective date, governing law, and counterparty.
- Drawing sheet number must match title block and file metadata.

## Rule Types

- Field comparison.
- Arithmetic reconciliation.
- Required section.
- Cross-document consistency.
- External system lookup.
- Human-review escalation.

## Governance

Business rules should be versioned, testable, and auditable. Changes require author, reason, timestamp, and expected impact.

The canonical catalog of built-in business rules is maintained in [../13-evaluation/business-rules-catalog.md](../13-evaluation/business-rules-catalog.md). Project-specific rules should inherit from catalog patterns where possible.
