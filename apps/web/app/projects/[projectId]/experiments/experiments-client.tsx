"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import type {
  ApiErrorEnvelope,
  EvaluationRunView,
  ExperimentView,
  RunComparisonView,
} from "../../../lib/experiment-types";

const API_BASE =
  process.env.NEXT_PUBLIC_DOCSCOPE_API_BASE_URL ?? "http://127.0.0.1:8000";

type ExperimentsClientProps = {
  projectId: string;
  initialExperimentId: string | null;
  initialBaselineRunId: string | null;
  initialCandidateRunId: string | null;
};

export default function ExperimentsClient({
  projectId,
  initialExperimentId,
  initialBaselineRunId,
  initialCandidateRunId,
}: ExperimentsClientProps) {
  const router = useRouter();
  const [experiments, setExperiments] = useState<ExperimentView[]>([]);
  const [runs, setRuns] = useState<EvaluationRunView[]>([]);
  const [selectedExperimentId, setSelectedExperimentId] = useState<
    string | null
  >(initialExperimentId);
  const [baselineRunId, setBaselineRunId] = useState<string | null>(
    initialBaselineRunId,
  );
  const [candidateRunId, setCandidateRunId] = useState<string | null>(
    initialCandidateRunId,
  );
  const [comparison, setComparison] = useState<RunComparisonView | null>(null);
  const [listState, setListState] = useState<"idle" | "loading" | "error">(
    "idle",
  );
  const [compareState, setCompareState] = useState<
    "idle" | "loading" | "error"
  >("idle");
  const [error, setError] = useState<string | null>(null);

  const selectedExperiment = useMemo(
    () =>
      experiments.find(
        (experiment) => experiment.experiment_id === selectedExperimentId,
      ) ?? null,
    [experiments, selectedExperimentId],
  );

  const visibleRuns = useMemo(
    () =>
      selectedExperimentId
        ? runs.filter((run) => run.experiment_id === selectedExperimentId)
        : runs,
    [runs, selectedExperimentId],
  );

  const selectedBaselineRun = useMemo(
    () => runs.find((run) => run.evaluation_run_id === baselineRunId) ?? null,
    [baselineRunId, runs],
  );

  const selectedCandidateRun = useMemo(
    () => runs.find((run) => run.evaluation_run_id === candidateRunId) ?? null,
    [candidateRunId, runs],
  );

  const updateUrl = useCallback(
    (
      experimentId: string | null,
      baselineId: string | null,
      candidateId: string | null,
    ) => {
      const params = new URLSearchParams();
      if (experimentId) {
        params.set("experimentId", experimentId);
      }
      if (baselineId) {
        params.set("baselineRunId", baselineId);
      }
      if (candidateId) {
        params.set("candidateRunId", candidateId);
      }
      const query = params.toString();
      router.replace(
        `/projects/${encodeURIComponent(projectId)}/experiments${query ? `?${query}` : ""}`,
        { scroll: false },
      );
    },
    [projectId, router],
  );

  const loadData = useCallback(async () => {
    setListState("loading");
    setError(null);
    try {
      const [experimentPage, evaluationPage] = await Promise.all([
        requestJson<{ items: ExperimentView[] }>(
          `/api/v1/projects/${encodeURIComponent(projectId)}/experiments`,
        ),
        requestJson<{ items: EvaluationRunView[] }>(
          `/api/v1/projects/${encodeURIComponent(projectId)}/evaluations`,
        ),
      ]);
      setExperiments(experimentPage.items);
      setRuns(evaluationPage.items);
      setSelectedExperimentId(
        (current) => current ?? experimentPage.items[0]?.experiment_id ?? null,
      );
      setBaselineRunId(
        (current) =>
          current ?? evaluationPage.items[0]?.evaluation_run_id ?? null,
      );
      setCandidateRunId(
        (current) =>
          current ?? evaluationPage.items[1]?.evaluation_run_id ?? null,
      );
      setListState("idle");
    } catch (caught) {
      setListState("error");
      setError(errorMessage(caught));
    }
  }, [projectId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    updateUrl(selectedExperimentId, baselineRunId, candidateRunId);
  }, [baselineRunId, candidateRunId, selectedExperimentId, updateUrl]);

  useEffect(() => {
    if (!baselineRunId || !candidateRunId || baselineRunId === candidateRunId) {
      setComparison(null);
      return;
    }
    let canceled = false;
    async function loadComparison() {
      setCompareState("loading");
      setError(null);
      try {
        const detail = await requestJson<RunComparisonView>(
          `/api/v1/projects/${encodeURIComponent(projectId)}/experiment-comparisons`,
          {
            body: JSON.stringify({
              baseline_evaluation_run_id: baselineRunId,
              candidate_evaluation_run_id: candidateRunId,
            }),
            headers: { "Content-Type": "application/json" },
            method: "POST",
          },
        );
        if (!canceled) {
          setComparison(detail);
          setCompareState("idle");
        }
      } catch (caught) {
        if (!canceled) {
          setComparison(null);
          setCompareState("error");
          setError(errorMessage(caught));
        }
      }
    }
    void loadComparison();
    return () => {
      canceled = true;
    };
  }, [baselineRunId, candidateRunId, projectId]);

  function selectExperiment(experimentId: string) {
    const experimentRuns = runs.filter(
      (run) => run.experiment_id === experimentId,
    );
    setSelectedExperimentId(experimentId);
    setBaselineRunId(experimentRuns[0]?.evaluation_run_id ?? null);
    setCandidateRunId(experimentRuns[1]?.evaluation_run_id ?? null);
  }

  return (
    <main className="min-h-screen bg-[#f6f7f4] text-[#17211d]">
      <header className="border-b border-[#d8ded7] bg-white/95">
        <div className="mx-auto flex max-w-[1500px] flex-col gap-4 px-4 py-4 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-normal text-[#60726a]">
              DocScope / Experiments
            </p>
            <h1 className="mt-1 text-2xl font-semibold tracking-normal text-[#17211d]">
              {projectId}
            </h1>
          </div>
          <div className="grid grid-cols-2 gap-2 text-sm md:grid-cols-4">
            <Metric label="Experiments" value={experiments.length.toString()} />
            <Metric label="Runs" value={runs.length.toString()} />
            <Metric
              label="Baseline"
              value={baselineRunId ? shortId(baselineRunId, 12) : "None"}
            />
            <Metric
              label="Status"
              value={comparison?.compatibility_status ?? compareState}
            />
          </div>
        </div>
      </header>

      <div className="mx-auto grid max-w-[1500px] gap-4 px-4 py-4 xl:grid-cols-[390px_minmax(0,1fr)]">
        <aside className="min-h-[620px] border border-[#d8ded7] bg-white">
          <div className="border-b border-[#d8ded7] p-3">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-sm font-semibold text-[#17211d]">
                Experiment Set
              </h2>
              <button
                className="h-9 border border-[#9aa9a2] bg-white px-3 text-sm font-semibold text-[#17211d] disabled:cursor-not-allowed disabled:opacity-50"
                disabled={listState === "loading"}
                onClick={() => void loadData()}
                type="button"
              >
                {listState === "loading" ? "Loading" : "Refresh"}
              </button>
            </div>
          </div>

          <div className="max-h-[350px] overflow-y-auto border-b border-[#d8ded7]">
            {listState === "error" ? (
              <EmptyState
                title="Experiments unavailable"
                body={error ?? "Request failed."}
              />
            ) : experiments.length === 0 && listState !== "loading" ? (
              <EmptyState
                title="No experiments"
                body="P10 experiments appear here after creation."
              />
            ) : (
              <div className="divide-y divide-[#e3e7e2]">
                {experiments.map((experiment) => (
                  <button
                    className={`block w-full px-3 py-3 text-left transition ${
                      experiment.experiment_id === selectedExperimentId
                        ? "bg-[#e9f5ef]"
                        : "bg-white hover:bg-[#f3f6f1]"
                    }`}
                    key={experiment.experiment_id}
                    onClick={() => selectExperiment(experiment.experiment_id)}
                    type="button"
                  >
                    <div className="flex items-center justify-between gap-3">
                      <span className="truncate text-sm font-semibold">
                        {experiment.name}
                      </span>
                      <StatusBadge status={experiment.status} />
                    </div>
                    <p className="mt-2 font-mono text-xs text-[#60726a]">
                      {shortId(experiment.experiment_id, 18)}
                    </p>
                    <p className="mt-2 text-xs text-[#42534b]">
                      Dataset {shortId(experiment.dataset_version_id, 14)} / GT{" "}
                      {shortId(experiment.ground_truth_set_id, 14)}
                    </p>
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="p-3">
            <h2 className="mb-3 text-sm font-semibold text-[#17211d]">
              Evaluation Runs
            </h2>
            <div className="space-y-3">
              <RunSelect
                label="Baseline"
                onChange={setBaselineRunId}
                runs={visibleRuns}
                value={baselineRunId}
              />
              <RunSelect
                label="Candidate"
                onChange={setCandidateRunId}
                runs={visibleRuns}
                value={candidateRunId}
              />
            </div>
          </div>
        </aside>

        <section className="min-w-0 border border-[#d8ded7] bg-white">
          {!selectedExperiment ? (
            <EmptyState
              title="Select an experiment"
              body="Comparison controls activate once runs exist."
            />
          ) : (
            <ComparisonWorkspace
              baselineRun={selectedBaselineRun}
              candidateRun={selectedCandidateRun}
              compareState={compareState}
              comparison={comparison}
              error={error}
              experiment={selectedExperiment}
              projectId={projectId}
            />
          )}
        </section>
      </div>
    </main>
  );
}

function ComparisonWorkspace({
  baselineRun,
  candidateRun,
  compareState,
  comparison,
  error,
  experiment,
  projectId,
}: {
  baselineRun: EvaluationRunView | null;
  candidateRun: EvaluationRunView | null;
  compareState: "idle" | "loading" | "error";
  comparison: RunComparisonView | null;
  error: string | null;
  experiment: ExperimentView;
  projectId: string;
}) {
  return (
    <div>
      <div className="border-b border-[#d8ded7] p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0">
            <p className="text-xs font-semibold uppercase tracking-normal text-[#60726a]">
              {shortId(experiment.experiment_id, 18)}
            </p>
            <h2 className="mt-1 text-xl font-semibold text-[#17211d]">
              {experiment.name}
            </h2>
            {experiment.hypothesis ? (
              <p className="mt-2 max-w-3xl text-sm text-[#42534b]">
                {experiment.hypothesis}
              </p>
            ) : null}
          </div>
          <div className="grid min-w-[280px] grid-cols-2 gap-2 text-sm">
            <Metric
              label="Dataset"
              value={shortId(experiment.dataset_version_id, 14)}
            />
            <Metric
              label="Labels"
              value={shortId(experiment.ground_truth_set_id, 14)}
            />
          </div>
        </div>
      </div>

      <div className="grid gap-0 border-b border-[#d8ded7] lg:grid-cols-2">
        <RunPanel label="Baseline" projectId={projectId} run={baselineRun} />
        <RunPanel label="Candidate" projectId={projectId} run={candidateRun} />
      </div>

      {baselineRun?.evaluation_run_id === candidateRun?.evaluation_run_id ? (
        <EmptyState
          title="Choose two runs"
          body="Baseline and candidate must be different evaluation runs."
        />
      ) : compareState === "loading" ? (
        <EmptyState
          title="Loading comparison"
          body="Checking run compatibility and aggregate metrics."
        />
      ) : compareState === "error" ? (
        <EmptyState
          title="Comparison unavailable"
          body={error ?? "Request failed."}
        />
      ) : comparison ? (
        <div className="p-4">
          <div className="mb-4 flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-normal text-[#60726a]">
                Compatibility
              </p>
              <h3 className="mt-1 text-lg font-semibold text-[#17211d]">
                {comparison.compatibility_status}
              </h3>
            </div>
            <p className="text-sm text-[#60726a]">
              Compared {formatDateTime(comparison.compared_at)}
            </p>
          </div>
          {comparison.issues.length > 0 ? (
            <div className="mb-4 divide-y divide-[#e8d6cf] border border-[#e0b9aa] bg-[#fff8f5]">
              {comparison.issues.map((issue) => (
                <div
                  className="p-3 text-sm"
                  key={`${issue.code}-${issue.message}`}
                >
                  <p className="font-semibold text-[#7a2e1d]">{issue.code}</p>
                  <p className="mt-1 text-[#673225]">{issue.message}</p>
                </div>
              ))}
            </div>
          ) : null}
          <MetricTable comparison={comparison} />
        </div>
      ) : (
        <EmptyState
          title="No comparison"
          body="Select baseline and candidate runs to compare."
        />
      )}
    </div>
  );
}

function RunPanel({
  label,
  projectId,
  run,
}: {
  label: string;
  projectId: string;
  run: EvaluationRunView | null;
}) {
  if (!run) {
    return (
      <div className="border-b border-[#d8ded7] p-4 lg:border-b-0 lg:border-r">
        <p className="text-sm font-semibold text-[#17211d]">{label}</p>
        <p className="mt-2 text-sm text-[#60726a]">No run selected.</p>
      </div>
    );
  }
  const traceHref = `/projects/${encodeURIComponent(projectId)}/traces?runId=${encodeURIComponent(
    run.pipeline_version_ids[0] ?? run.evaluation_run_id,
  )}`;
  return (
    <div className="border-b border-[#d8ded7] p-4 lg:border-b-0 lg:border-r">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-semibold text-[#17211d]">{label}</p>
        <StatusBadge status={run.status} />
      </div>
      <h3 className="mt-2 truncate text-base font-semibold">{run.name}</h3>
      <p className="mt-2 font-mono text-xs text-[#60726a]">
        {run.evaluation_run_id}
      </p>
      <div className="mt-3 grid gap-2 text-xs text-[#42534b] md:grid-cols-2">
        <span>Dataset {shortId(run.dataset_version_id, 14)}</span>
        <span>Labels {shortId(run.ground_truth_set_id, 14)}</span>
        <span>Pipelines {run.pipeline_version_ids.length}</span>
        <span>Metrics {run.metric_definition_ids.length}</span>
      </div>
      <a
        className="mt-3 inline-flex h-9 items-center border border-[#9aa9a2] bg-white px-3 text-sm font-semibold text-[#17211d]"
        href={traceHref}
      >
        Open Trace Evidence
      </a>
    </div>
  );
}

function MetricTable({ comparison }: { comparison: RunComparisonView }) {
  if (comparison.metric_comparisons.length === 0) {
    return (
      <EmptyState
        title="No metrics"
        body="Completed runs do not have comparable aggregate metrics yet."
      />
    );
  }
  return (
    <div className="overflow-x-auto border border-[#d8ded7]">
      <table className="min-w-full border-collapse text-left text-sm">
        <thead className="bg-[#f3f6f1] text-xs uppercase tracking-normal text-[#60726a]">
          <tr>
            <th className="border-b border-[#d8ded7] px-3 py-2 font-semibold">
              Metric
            </th>
            <th className="border-b border-[#d8ded7] px-3 py-2 font-semibold">
              Status
            </th>
            <th className="border-b border-[#d8ded7] px-3 py-2 font-semibold">
              Baseline
            </th>
            <th className="border-b border-[#d8ded7] px-3 py-2 font-semibold">
              Candidate
            </th>
            <th className="border-b border-[#d8ded7] px-3 py-2 font-semibold">
              Delta
            </th>
            <th className="border-b border-[#d8ded7] px-3 py-2 font-semibold">
              Relative
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[#e3e7e2]">
          {comparison.metric_comparisons.map((metric) => (
            <tr
              key={`${metric.metric_definition_id ?? metric.name}-${metric.name}`}
            >
              <td className="px-3 py-3">
                <p className="font-semibold text-[#17211d]">{metric.name}</p>
                <p className="mt-1 font-mono text-xs text-[#60726a]">
                  {metric.metric_definition_id ?? "unversioned"} / {metric.unit}
                </p>
              </td>
              <td className="px-3 py-3">
                <StatusBadge status={metric.status} />
              </td>
              <td className="px-3 py-3 font-mono">
                {formatValue(metric.baseline_value)}
              </td>
              <td className="px-3 py-3 font-mono">
                {formatValue(metric.candidate_value)}
              </td>
              <td className="px-3 py-3 font-mono">
                {formatSigned(metric.absolute_delta)}
              </td>
              <td className="px-3 py-3 font-mono">
                {formatPercent(metric.relative_delta_percent)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function RunSelect({
  label,
  onChange,
  runs,
  value,
}: {
  label: string;
  onChange: (value: string | null) => void;
  runs: EvaluationRunView[];
  value: string | null;
}) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-semibold uppercase tracking-normal text-[#60726a]">
        {label}
      </span>
      <select
        className="h-10 w-full border border-[#9aa9a2] bg-white px-2 text-sm text-[#17211d]"
        onChange={(event) => onChange(event.target.value || null)}
        value={value ?? ""}
      >
        <option value="">Select run</option>
        {runs.map((run) => (
          <option key={run.evaluation_run_id} value={run.evaluation_run_id}>
            {run.name} / {run.status} / {shortId(run.evaluation_run_id, 10)}
          </option>
        ))}
      </select>
    </label>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="border border-[#d8ded7] bg-[#f8faf7] px-3 py-2">
      <p className="text-xs font-semibold uppercase tracking-normal text-[#60726a]">
        {label}
      </p>
      <p className="mt-1 truncate text-sm font-semibold text-[#17211d]">
        {value}
      </p>
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const tone =
    status === "comparable" || status === "succeeded" || status === "completed"
      ? "border-[#8fb9a3] bg-[#edf8f2] text-[#1f5b40]"
      : status === "not_comparable" || status === "failed"
        ? "border-[#e0b9aa] bg-[#fff8f5] text-[#7a2e1d]"
        : "border-[#d8ded7] bg-[#f8faf7] text-[#60726a]";
  return (
    <span
      className={`inline-flex h-7 max-w-[160px] items-center border px-2 text-xs font-semibold ${tone}`}
    >
      <span className="truncate">{status}</span>
    </span>
  );
}

function EmptyState({ title, body }: { title: string; body: string }) {
  return (
    <div className="p-8 text-center">
      <p className="text-base font-semibold text-[#17211d]">{title}</p>
      <p className="mt-2 text-sm text-[#60726a]">{body}</p>
    </div>
  );
}

async function requestJson<Result>(
  path: string,
  init: RequestInit = {},
): Promise<Result> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init.headers ?? {}),
    },
  });
  if (!response.ok) {
    const body = (await response
      .json()
      .catch(() => null)) as ApiErrorEnvelope | null;
    throw new Error(
      body?.error?.message ??
        body?.detail?.error?.message ??
        response.statusText,
    );
  }
  return (await response.json()) as Result;
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Request failed.";
}

function shortId(value: string, length: number): string {
  return value.length <= length ? value : `${value.slice(0, length)}...`;
}

function formatDateTime(value: string): string {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function formatValue(value: string | number | null): string {
  if (value === null || value === undefined) {
    return "n/a";
  }
  return Number(value).toLocaleString(undefined, { maximumFractionDigits: 6 });
}

function formatSigned(value: string | number | null): string {
  if (value === null || value === undefined) {
    return "n/a";
  }
  const numeric = Number(value);
  const formatted = numeric.toLocaleString(undefined, {
    maximumFractionDigits: 6,
  });
  return numeric > 0 ? `+${formatted}` : formatted;
}

function formatPercent(value: string | number | null): string {
  if (value === null || value === undefined) {
    return "n/a";
  }
  return `${formatSigned(value)}%`;
}
