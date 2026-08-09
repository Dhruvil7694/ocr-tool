# Feature: Validators

## Purpose

Validators turn extraction expectations into repeatable quality checks.

## Customization Model

MVP customization uses validator configuration and DSL rules. Custom code validators require signed plugin packages and sandboxed execution, and are not part of the hosted MVP until plugin security is complete.

## Built-In Validators

P08 implements the deterministic subset below for ingested runs. Layout, reading order, field consistency, model-assisted checks, and customer plugin validators remain future work.

### Required Field Validator

Checks whether a configured field exists and has a non-empty value.

### Subtotal Validator

Checks whether configured component fields reconcile to a configured total field within tolerance.

### Date Validator

Checks date parseability, allowed formats, date ranges, and chronological order.

### Regex Validator

Checks field values against configured regular expressions.

### Layout Validator

Checks expected spatial relationships, such as signature below terms or totals near the bottom of an invoice.

Status: deferred beyond P08.

### Reading Order Validator

Checks whether extracted text order matches visual document order.

Status: deferred beyond P08.

### Currency Validator

Checks currency symbol, ISO code, decimal precision, thousands separators, and mixed-currency conflicts.

### Field Consistency Validator

Checks whether repeated fields match across pages, tables, headers, and summaries.

Status: deferred beyond P08.

### Duplicate Field Validator

Detects when the same logical field is extracted multiple times without disambiguation.

### Document Integrity Validator

Checks terminal run status, document page presence, and normalized trace artifact presence in P08. Broader corruption, required-section, unreadable-page, and checksum consistency checks are deferred.

## Acceptance Criteria

- Each validator stores evidence.
- Validator configuration is versioned.
- Validator plugin version is recorded when a plugin produced the result.
- Validator failures can be classified and commented on.
