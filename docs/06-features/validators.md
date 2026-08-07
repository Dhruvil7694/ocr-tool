# Feature: Validators

## Purpose

Validators turn extraction expectations into repeatable quality checks.

## Customization Model

MVP customization uses validator configuration and DSL rules. Custom code validators require signed plugin packages and sandboxed execution, and are not part of the hosted MVP until plugin security is complete.

## Built-In Validators

### Subtotal Validator

Checks whether line items, tax, discount, and subtotal fields reconcile.

### Date Validator

Checks date parseability, allowed formats, date ranges, and chronological order.

### Regex Validator

Checks field values against configured regular expressions.

### Layout Validator

Checks expected spatial relationships, such as signature below terms or totals near the bottom of an invoice.

### Reading Order Validator

Checks whether extracted text order matches visual document order.

### Currency Validator

Checks currency symbol, ISO code, decimal precision, thousands separators, and mixed-currency conflicts.

### Field Consistency Validator

Checks whether repeated fields match across pages, tables, headers, and summaries.

### Duplicate Field Validator

Detects when the same logical field is extracted multiple times without disambiguation.

### Document Integrity Validator

Checks missing pages, corrupted renderings, required sections, unreadable pages, and checksum consistency.

## Acceptance Criteria

- Each validator stores evidence.
- Validator configuration is versioned.
- Validator plugin version is recorded when a plugin produced the result.
- Validator failures can be classified and commented on.
