# State Management

## Server State

Use query-based server state for projects, documents, artifacts, lineage, runs, validators, metrics, comments, datasets, dataset versions, ground-truth sets, experiments, evaluations, and reports. Cache keys must include tenant and project context.

## Local UI State

Keep local state near the component:

- Selected page.
- Selected bounding box.
- Active overlay layers.
- Split-view width.
- Open panels.
- Table sorting and filters.

## URL State

Persist shareable debugging context in the URL:

- Project id.
- Document id.
- Run ids.
- Page number.
- Selected field or validation result.
- Selected artifact lineage node.
- Active tab.

## Realtime State

Processing status, worker progress, and comments can use WebSockets or server-sent events. Realtime events should invalidate server-state queries rather than becoming a separate source of truth.

## Optimistic Updates

Use optimistic updates only for low-risk interactions such as resolving comments or changing review labels. Do not optimistically mark processing jobs complete.
