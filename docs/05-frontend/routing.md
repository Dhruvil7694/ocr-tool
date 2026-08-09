# Routing

## Route Map

- `/`: redirect to last active project or dashboard.
- `/projects`: project list.
- `/projects/new`: create project.
- `/projects/[projectId]`: project dashboard.
- `/projects/[projectId]/traces`: trace and artifact explorer.
- `/projects/[projectId]/documents`: document list.
- `/projects/[projectId]/documents/upload`: upload document.
- `/documents/[documentId]`: document viewer.
- `/documents/[documentId]/compare`: OCR compare.
- `/projects/[projectId]/datasets`: dataset list.
- `/datasets/[datasetId]`: dataset detail and ground-truth coverage.
- `/dataset-versions/[datasetVersionId]`: frozen dataset version detail.
- `/datasets/[datasetId]/annotations`: annotation workspace.
- `/projects/[projectId]/experiments`: experiment list, evaluation-run selection, and baseline/candidate comparison.
- `/experiments/[experimentId]`: experiment detail.
- `/projects/[projectId]/evaluations`: evaluation list.
- `/evaluations/[evaluationRunId]`: evaluation detail.
- `/projects/[projectId]/leaderboard`: benchmark leaderboard.
- `/projects/[projectId]/metrics`: metrics dashboard.
- `/projects/[projectId]/reports`: report list.
- `/reports/[reportId]`: report detail.
- `/projects/[projectId]/assistant`: AI assistant.
- `/projects/[projectId]/settings`: settings.

## Navigation State

Project id, document id, run id, selected stage id, selected artifact id, selected page, selected field, and comparison run ids should be URL-addressable when practical so debugging links are shareable. P07 supports `runId`, `stageId`, and `artifactId` query state on `/projects/[projectId]/traces`. P10 supports `experimentId`, `baselineRunId`, and `candidateRunId` query state on `/projects/[projectId]/experiments`.

## Access Control

Routes must check authentication and project authorization before rendering sensitive data.
