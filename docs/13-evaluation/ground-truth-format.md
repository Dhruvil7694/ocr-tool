# Ground Truth Format

## Purpose

Ground truth defines expected document outputs for evaluation. It belongs to a locked ground-truth set tied to one dataset version and one extraction schema version.

## JSON Shape

```json
{
  "documentId": "doc_123",
  "schemaVersion": "invoice-v1",
  "groundTruthSetVersion": "gt-v1",
  "fields": [
    {
      "key": "invoice_number",
      "value": "INV-1001",
      "type": "string",
      "required": true,
      "pageNumber": 1,
      "bbox": { "x": 0.12, "y": 0.18, "width": 0.21, "height": 0.03 }
    }
  ],
  "tables": [
    {
      "key": "line_items",
      "columns": ["description", "quantity", "unit_price", "amount"],
      "rows": [
        ["Consulting", "2", "500.00", "1000.00"]
      ]
    }
  ]
}
```

## Requirements

- Field keys must match the project extraction schema.
- Values must include expected type.
- Required fields must be explicit.
- Bounding boxes are optional but required for layout metrics.
- Tables must define columns and rows.
- Ground truth changes create a new version.
- Locked ground-truth sets cannot be edited. Corrections create a new ground-truth set version.

## Import Validation

Imports fail when:

- Document ids do not belong to the dataset.
- Field keys are unknown.
- Value types are invalid.
- Required table structure is malformed.
- Duplicate field keys conflict without multi-value configuration.
- The ground-truth set is locked and the request attempts mutation.
