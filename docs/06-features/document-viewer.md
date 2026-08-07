# Feature: Document Viewer

## Purpose

The document viewer is the central debugging surface for page images, OCR text, boxes, fields, tables, validation results, and comments.

## Capabilities

- Page thumbnail navigation.
- Zoom, pan, rotate, and fit controls.
- Toggle overlays for words, lines, fields, tables, low confidence, and validation failures.
- Inspect selected boxes and fields.
- View OCR text and raw provider references.
- Add comments at document, page, field, or validation-result level.

## Panels

- Left: page navigation.
- Center: document canvas.
- Right: inspector for selected artifact.
- Bottom or side tab: validation results and comments.

## Acceptance Criteria

- Selecting a validation result highlights supporting evidence.
- Overlay coordinates remain aligned at all zoom levels.
- Large documents load pages lazily.
