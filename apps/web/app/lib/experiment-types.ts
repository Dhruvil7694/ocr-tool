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

export type ExperimentView = {
  experiment_id: string;
  organization_id: string;
  project_id: string;
  name: string;
  hypothesis: string | null;
  baseline_pipeline_version_id: string;
  candidate_pipeline_version_ids: string[];
  dataset_version_id: string;
  ground_truth_set_id: string;
  status: string;
  created_by_user_id: string;
  created_at: string;
  updated_at: string;
};

export type EvaluationRunView = {
  evaluation_run_id: string;
  organization_id: string;
  project_id: string;
  name: string;
  experiment_id: string | null;
  dataset_version_id: string;
  ground_truth_set_id: string;
  pipeline_version_ids: string[];
  metric_definition_ids: string[];
  metric_config: Record<string, unknown>;
  status: string;
  started_at: string | null;
  completed_at: string | null;
  created_by_user_id: string;
  created_at: string;
};

export type CompatibilityIssue = {
  code: string;
  message: string;
  baseline_value: unknown;
  candidate_value: unknown;
};

export type MetricComparisonView = {
  name: string;
  metric_definition_id: string | null;
  unit: string;
  status: string;
  baseline_metric_id: string | null;
  candidate_metric_id: string | null;
  baseline_value: string | number | null;
  candidate_value: string | number | null;
  absolute_delta: string | number | null;
  relative_delta_percent: string | number | null;
  dimensions: Record<string, unknown> | null;
};

export type RunComparisonView = {
  project_id: string;
  baseline_evaluation_run_id: string;
  candidate_evaluation_run_id: string;
  compatibility_status: string;
  issues: CompatibilityIssue[];
  metric_comparisons: MetricComparisonView[];
  compared_at: string;
};
