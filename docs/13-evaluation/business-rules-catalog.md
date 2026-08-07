# Business Rules Catalog

## Purpose

This catalog defines reusable business-rule patterns for document AI validation. Project-specific rules may extend these patterns with project configuration.

## Invoice Rules

### Invoice Total Reconciliation

Checks that subtotal, tax, discount, shipping, and total reconcile within configured tolerance.

### Purchase Order Match

Checks invoice purchase-order number and total against imported purchase-order data.

### Supplier Identity Consistency

Checks supplier name, tax id, bank account, and address consistency across header and payment sections.

## Bank Statement Rules

### Balance Reconciliation

Checks that opening balance plus credits minus debits equals closing balance.

### Transaction Date Range

Checks that transaction dates fall within the statement period.

### Duplicate Transaction Detection

Checks duplicate rows by date, amount, description, and balance.

## Contract Rules

### Required Clause Presence

Checks for configured required clauses such as term, termination, jurisdiction, confidentiality, and limitation of liability.

### Signature Completeness

Checks whether required parties have signature evidence and dates.

### Effective Date Consistency

Checks effective date against signature date and contract metadata.

## Drawing and Form Rules

### Title Block Consistency

Checks sheet number, revision, project name, and discipline against file metadata.

### Required Stamp Detection

Checks for expected approval stamps, seals, or review marks.

### Checkbox Completeness

Checks required checkbox groups for exactly one or at-least-one selected option.

## Rule Governance

Each rule has a type, scope, configuration schema, severity, test fixtures, and version. Rule updates must not retroactively change historical evaluation meaning.
