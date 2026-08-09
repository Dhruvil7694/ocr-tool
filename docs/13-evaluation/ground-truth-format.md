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

## P09 Stored Record Contract

P09 persists one field-level ground-truth record per `ground_truth_set_id`, `document_id`, and `field_key`.

Each imported record contains:

- `document_id`: document that belongs to the frozen dataset version.
- `field_key`: expected extraction field.
- `expected_value`: JSON-serializable expected value.
- `value_type`: `string`, `number`, `currency`, `date`, `boolean`, `address`, or `json`.
- `source`: `human`, `imported`, or `synthetic`.
- `page_id`: optional page reference that must belong to the labeled document.
- `bbox`: optional object with positive `x`, `y`, `width`, and `height`.

Missing expected values are represented explicitly as `{"missing": true}`. Table-level expectations are deferred from scoring in P09; they may be imported as `value_type = "json"` records until P10/P11 add table-specific comparison behavior.

## Implemented API Contract

P09 exposes:

- `GET /api/v1/dataset-versions/{datasetVersionId}/ground-truth-sets`
- `POST /api/v1/dataset-versions/{datasetVersionId}/ground-truth-sets`
- `PUT /api/v1/ground-truth-sets/{groundTruthSetId}/records`
- `POST /api/v1/ground-truth-sets/{groundTruthSetId}/lock`

Ground-truth set creation requires `version_key`, `schema_version_id`, and `created_by_user_id`. Records can be imported or upserted only while the set is `draft`. Locking computes final coverage and makes the set immutable.

## Import Validation

Imports fail when:

- Document ids do not belong to the dataset.
- Field keys are unknown.
- Value types are invalid.
- Required table structure is malformed.
- Duplicate field keys conflict without multi-value configuration.
- The ground-truth set is locked and the request attempts mutation.
