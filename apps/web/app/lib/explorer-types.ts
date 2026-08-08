export type TraceStatus =
  "pending" | "running" | "succeeded" | "failed" | "canceled";

export type TraceSummary = {
  run_id: string;
  organization_id: string;
  project_id: string;
  document_id: string;
  document_filename: string;
  status: TraceStatus | string;
  engine_name: string;
  engine_version: string;
  pipeline_version_id: string | null;
  external_run_id: string | null;
  started_at: string | null;
  completed_at: string | null;
  duration_ms: number | null;
  error_code: string | null;
  error_message: string | null;
  artifact_count: number;
  field_count: number;
  box_count: number;
  table_count: number;
  created_at: string;
};

export type TraceListPage = {
  items: TraceSummary[];
  nextCursor: string | null;
  hasMore: boolean;
};

export type PipelineVersionView = {
  pipeline_version_id: string | null;
  name: string | null;
  version_key: string | null;
  engine_name: string;
  engine_version: string;
  prompt_version_id: string | null;
  schema_version_id: string | null;
  plugin_version_id: string | null;
};

export type ReplayStatusView = {
  status: "complete" | "partial" | string;
  missing_artifact_ids: string[];
  reason: string | null;
};

export type StageView = {
  stage_id: string;
  stage_type: string;
  order: number;
  status: string;
  started_at: string;
  finished_at: string;
  duration_ms: number;
  input_artifact_ids: string[];
  output_artifact_ids: string[];
  parent_stage_ids: string[];
  provider: string | null;
  provider_version: string | null;
  metadata: Record<string, unknown>;
  errors: Record<string, unknown>[];
  warnings: string[];
};

export type ArtifactSummaryView = {
  artifact_id: string;
  kind: string;
  content_type: string;
  byte_size: number;
  checksum: string;
  logical_role: string | null;
  artifact_version: number;
  document_id: string | null;
  page_id: string | null;
  run_id: string | null;
  producer_type: string;
  producer_version: string;
  created_at: string;
  parent_count: number;
  child_count: number;
  retained: boolean;
};

export type FieldView = {
  field_id: string;
  field_key: string;
  field_label: string;
  value_type: string;
  value_text: string | null;
  normalized_value: unknown;
  confidence: number | null;
  page_id: string | null;
  bbox_id: string | null;
  source: Record<string, unknown> | null;
};

export type BoxView = {
  box_id: string;
  page_id: string;
  kind: string;
  label: string | null;
  text: string | null;
  confidence: number | null;
  x: number;
  y: number;
  width: number;
  height: number;
  source_ref: string | null;
};

export type TableView = {
  table_id: string;
  page_id: string;
  label: string | null;
  row_count: number;
  column_count: number;
  bbox: Record<string, unknown> | null;
  cells_artifact_id: string | null;
  confidence: number | null;
};

export type LineageNodeView = {
  artifact_id: string;
  kind: string;
  logical_role: string | null;
  content_type: string;
  run_id: string | null;
  created_at: string;
  retained: boolean;
};

export type LineageEdgeView = {
  parent_artifact_id: string;
  child_artifact_id: string;
  relationship: string;
  created_at: string;
  producing_stage_id: string | null;
  consuming_stage_id: string | null;
};

export type LineageGraphView = {
  nodes: LineageNodeView[];
  edges: LineageEdgeView[];
};

export type TraceDetailView = {
  summary: TraceSummary;
  pipeline: PipelineVersionView;
  replay_status: ReplayStatusView;
  stages: StageView[];
  artifacts: ArtifactSummaryView[];
  fields: FieldView[];
  boxes: BoxView[];
  tables: TableView[];
  lineage: LineageGraphView;
  errors: Record<string, unknown>[];
  warnings: string[];
  metadata: Record<string, unknown>;
};

export type ArtifactDetailView = {
  artifact: ArtifactSummaryView;
  lineage: LineageGraphView;
  access_available: boolean;
};

export type ArtifactAccessView = {
  artifact_id: string;
  mode: string;
  url: string;
  expires_at: string;
};

export type ApiErrorEnvelope = {
  detail?: {
    error?: {
      code?: string;
      message?: string;
    };
  };
  error?: {
    code?: string;
    message?: string;
  };
};
