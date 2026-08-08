# Feature: Document Viewer

## Purpose

The document viewer is the central debugging surface for page images, OCR text, boxes, fields, tables, validation results, and comments.

P07 introduces the first production viewer slice as `/projects/[projectId]/traces`. This trace and artifact explorer focuses on ingested run evidence before full document-canvas rendering exists.

## Capabilities

- Page thumbnail navigation.
- Zoom, pan, rotate, and fit controls.
- Toggle overlays for words, lines, fields, tables, low confidence, and validation failures.
- Inspect selected boxes and fields.
- View OCR text and raw provider references.
- Inspect run stages, replay status, artifact metadata, and artifact lineage from normalized trace evidence.
- Open authorized short-lived artifact URLs without exposing storage locators.
- Add comments at document, page, field, or validation-result level.

## Panels

- Left: page navigation.
- Center: document canvas.
- Right: inspector for selected artifact.
- Bottom or side tab: validation results and comments.
- P07 trace explorer: left run list, center run/stage/extraction/lineage workspace, right selection inspector.

## Acceptance Criteria

- Selecting a validation result highlights supporting evidence.
- Overlay coordinates remain aligned at all zoom levels.
- Large documents load pages lazily.
- Missing retained trace artifacts show partial replay status instead of a successful empty viewer.
- Artifact access goes through authorization and signed URL generation.
