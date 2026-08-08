"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import type {
  ApiErrorEnvelope,
  ArtifactAccessView,
  ArtifactDetailView,
  ArtifactSummaryView,
  BoxView,
  FieldView,
  LineageEdgeView,
  StageView,
  TableView,
  TraceDetailView,
  TraceListPage,
  TraceSummary,
} from "../../../lib/explorer-types";
import {
  artifactLabel,
  confidenceLabel,
  formatBytes,
  formatDateTime,
  formatDuration,
  shortId,
  stageArtifacts,
  statusTone,
  traceStats,
} from "../../../lib/explorer-state";

const API_BASE =
  process.env.NEXT_PUBLIC_DOCSCOPE_API_BASE_URL ?? "http://127.0.0.1:8000";

type ExplorerProps = {
  projectId: string;
  initialRunId: string | null;
  initialStageId: string | null;
  initialArtifactId: string | null;
};

type Filters = {
  status: string;
  provider: string;
  documentId: string;
  executionId: string;
};

type Panel = "overview" | "artifacts" | "extraction" | "lineage";

const EMPTY_FILTERS: Filters = {
  status: "",
  provider: "",
  documentId: "",
  executionId: "",
};

export default function TraceExplorerClient({
  projectId,
  initialRunId,
  initialStageId,
  initialArtifactId,
}: ExplorerProps) {
  const router = useRouter();
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [traces, setTraces] = useState<TraceSummary[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(
    initialRunId,
  );
  const [selectedStageId, setSelectedStageId] = useState<string | null>(
    initialStageId,
  );
  const [selectedArtifactId, setSelectedArtifactId] = useState<string | null>(
    initialArtifactId,
  );
  const [activePanel, setActivePanel] = useState<Panel>("overview");
  const [traceDetail, setTraceDetail] = useState<TraceDetailView | null>(null);
  const [artifactDetail, setArtifactDetail] =
    useState<ArtifactDetailView | null>(null);
  const [listState, setListState] = useState<"idle" | "loading" | "error">(
    "idle",
  );
  const [detailState, setDetailState] = useState<"idle" | "loading" | "error">(
    "idle",
  );
  const [artifactState, setArtifactState] = useState<
    "idle" | "loading" | "error"
  >("idle");
  const [accessState, setAccessState] = useState<"idle" | "loading" | "error">(
    "idle",
  );
  const [error, setError] = useState<string | null>(null);

  const selectedStage = useMemo(
    () =>
      traceDetail?.stages.find((stage) => stage.stage_id === selectedStageId) ??
      null,
    [selectedStageId, traceDetail],
  );

  const selectedArtifact = useMemo(
    () =>
      traceDetail?.artifacts.find(
        (artifact) => artifact.artifact_id === selectedArtifactId,
      ) ??
      artifactDetail?.artifact ??
      null,
    [artifactDetail, selectedArtifactId, traceDetail],
  );

  const updateUrl = useCallback(
    (
      runId: string | null,
      stageId: string | null,
      artifactId: string | null,
    ) => {
      const params = new URLSearchParams();
      if (runId) {
        params.set("runId", runId);
      }
      if (stageId) {
        params.set("stageId", stageId);
      }
      if (artifactId) {
        params.set("artifactId", artifactId);
      }
      const query = params.toString();
      router.replace(
        `/projects/${encodeURIComponent(projectId)}/traces${query ? `?${query}` : ""}`,
        { scroll: false },
      );
    },
    [projectId, router],
  );

  const loadTraces = useCallback(
    async (cursor: string | null = null) => {
      setListState("loading");
      setError(null);
      try {
        const params = new URLSearchParams({ limit: "25" });
        if (cursor) {
          params.set("cursor", cursor);
        }
        if (filters.status) {
          params.set("status", filters.status);
        }
        if (filters.provider) {
          params.set("provider", filters.provider);
        }
        if (filters.documentId) {
          params.set("document_id", filters.documentId);
        }
        if (filters.executionId) {
          params.set("execution_id", filters.executionId);
        }
        const page = await requestJson<TraceListPage>(
          `/api/v1/projects/${encodeURIComponent(projectId)}/traces?${params.toString()}`,
        );
        setTraces((current) =>
          cursor ? [...current, ...page.items] : page.items,
        );
        setNextCursor(page.nextCursor);
        setListState("idle");
        setSelectedRunId((current) => current ?? page.items[0]?.run_id ?? null);
      } catch (caught) {
        setListState("error");
        setError(errorMessage(caught));
      }
    },
    [filters, projectId],
  );

  useEffect(() => {
    void loadTraces();
  }, [loadTraces]);

  useEffect(() => {
    updateUrl(selectedRunId, selectedStageId, selectedArtifactId);
  }, [selectedArtifactId, selectedRunId, selectedStageId, updateUrl]);

  useEffect(() => {
    if (!selectedRunId) {
      setTraceDetail(null);
      return;
    }
    let canceled = false;
    async function loadDetail() {
      setDetailState("loading");
      setError(null);
      try {
        const detail = await requestJson<TraceDetailView>(
          `/api/v1/projects/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(
            selectedRunId ?? "",
          )}`,
        );
        if (!canceled) {
          setTraceDetail(detail);
          setDetailState("idle");
          setSelectedStageId(
            (current) => current ?? detail.stages[0]?.stage_id ?? null,
          );
        }
      } catch (caught) {
        if (!canceled) {
          setDetailState("error");
          setTraceDetail(null);
          setError(errorMessage(caught));
        }
      }
    }
    void loadDetail();
    return () => {
      canceled = true;
    };
  }, [projectId, selectedRunId]);

  useEffect(() => {
    if (!selectedArtifactId) {
      setArtifactDetail(null);
      return;
    }
    let canceled = false;
    async function loadArtifact() {
      setArtifactState("loading");
      try {
        const detail = await requestJson<ArtifactDetailView>(
          `/api/v1/projects/${encodeURIComponent(projectId)}/artifacts/${encodeURIComponent(
            selectedArtifactId ?? "",
          )}`,
        );
        if (!canceled) {
          setArtifactDetail(detail);
          setArtifactState("idle");
        }
      } catch (caught) {
        if (!canceled) {
          setArtifactDetail(null);
          setArtifactState("error");
          setError(errorMessage(caught));
        }
      }
    }
    void loadArtifact();
    return () => {
      canceled = true;
    };
  }, [projectId, selectedArtifactId]);

  function selectRun(runId: string) {
    setSelectedRunId(runId);
    setSelectedStageId(null);
    setSelectedArtifactId(null);
    setActivePanel("overview");
  }

  function selectStage(stageId: string) {
    setSelectedStageId(stageId);
    setActivePanel("overview");
  }

  function selectArtifact(artifactId: string) {
    setSelectedArtifactId(artifactId);
    setActivePanel("artifacts");
  }

  async function openArtifactAccess() {
    if (!selectedArtifactId) {
      return;
    }
    setAccessState("loading");
    setError(null);
    try {
      const access = await requestJson<ArtifactAccessView>(
        `/api/v1/projects/${encodeURIComponent(projectId)}/artifacts/${encodeURIComponent(
          selectedArtifactId,
        )}/download-url`,
      );
      setAccessState("idle");
      window.open(access.url, "_blank", "noopener,noreferrer");
    } catch (caught) {
      setAccessState("error");
      setError(errorMessage(caught));
    }
  }

  return (
    <main className="min-h-screen bg-[#f6f7f4] text-[#17211d]">
      <header className="border-b border-[#d8ded7] bg-white/95">
        <div className="mx-auto flex max-w-[1500px] flex-col gap-4 px-4 py-4 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-normal text-[#60726a]">
              DocScope / Trace Explorer
            </p>
            <h1 className="mt-1 text-2xl font-semibold tracking-normal text-[#17211d]">
              {projectId}
            </h1>
          </div>
          <div className="grid grid-cols-2 gap-2 text-sm md:grid-cols-4">
            <Metric label="Runs" value={traces.length.toString()} />
            <Metric
              label="Selected"
              value={selectedRunId ? shortId(selectedRunId, 12) : "None"}
            />
            <Metric
              label="Replay"
              value={traceDetail?.replay_status.status ?? "n/a"}
            />
            <Metric
              label="Artifacts"
              value={(traceDetail?.artifacts.length ?? 0).toString()}
            />
          </div>
        </div>
      </header>

      <div className="mx-auto grid max-w-[1500px] gap-4 px-4 py-4 xl:grid-cols-[380px_minmax(0,1fr)]">
        <aside className="min-h-[620px] border border-[#d8ded7] bg-white">
          <div className="border-b border-[#d8ded7] p-3">
            <div className="grid grid-cols-2 gap-2">
              <FilterInput
                label="Status"
                onChange={(value) =>
                  setFilters((current) => ({ ...current, status: value }))
                }
                placeholder="succeeded"
                value={filters.status}
              />
              <FilterInput
                label="Provider"
                onChange={(value) =>
                  setFilters((current) => ({ ...current, provider: value }))
                }
                placeholder="external"
                value={filters.provider}
              />
              <FilterInput
                label="Document"
                onChange={(value) =>
                  setFilters((current) => ({ ...current, documentId: value }))
                }
                placeholder="document id"
                value={filters.documentId}
              />
              <FilterInput
                label="Execution"
                onChange={(value) =>
                  setFilters((current) => ({ ...current, executionId: value }))
                }
                placeholder="run id"
                value={filters.executionId}
              />
            </div>
          </div>

          <div className="max-h-[720px] overflow-y-auto">
            {listState === "error" ? (
              <EmptyState
                title="Trace list unavailable"
                body={error ?? "Request failed."}
              />
            ) : traces.length === 0 && listState !== "loading" ? (
              <EmptyState
                title="No traces found"
                body="Adjust filters or ingest a P06 trace."
              />
            ) : (
              <div className="divide-y divide-[#e3e7e2]">
                {traces.map((trace) => (
                  <button
                    className={`block w-full px-3 py-3 text-left transition ${
                      trace.run_id === selectedRunId
                        ? "bg-[#e9f5ef]"
                        : "bg-white hover:bg-[#f3f6f1]"
                    }`}
                    key={trace.run_id}
                    onClick={() => selectRun(trace.run_id)}
                    type="button"
                  >
                    <div className="flex items-center justify-between gap-3">
                      <span className="font-mono text-sm font-semibold text-[#17211d]">
                        {shortId(trace.run_id, 16)}
                      </span>
                      <StatusBadge status={trace.status} />
                    </div>
                    <p className="mt-2 truncate text-sm text-[#42534b]">
                      {trace.document_filename}
                    </p>
                    <p className="mt-1 text-xs text-[#60726a]">
                      {traceStats(trace)}
                    </p>
                    <p className="mt-2 text-xs text-[#60726a]">
                      {trace.engine_name} {trace.engine_version} /{" "}
                      {formatDuration(trace.duration_ms)}
                    </p>
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="border-t border-[#d8ded7] p-3">
            <button
              className="h-10 w-full border border-[#9aa9a2] bg-white px-3 text-sm font-semibold text-[#17211d] disabled:cursor-not-allowed disabled:opacity-50"
              disabled={!nextCursor || listState === "loading"}
              onClick={() => void loadTraces(nextCursor)}
              type="button"
            >
              {listState === "loading" ? "Loading" : "Load More"}
            </button>
          </div>
        </aside>

        <section className="min-w-0 border border-[#d8ded7] bg-white">
          {!selectedRunId ? (
            <EmptyState
              title="Select a trace"
              body="Runs appear here after P06 ingestion."
            />
          ) : detailState === "loading" && !traceDetail ? (
            <EmptyState
              title="Loading trace"
              body="Fetching stages, artifacts, and lineage."
            />
          ) : detailState === "error" ? (
            <EmptyState
              title="Trace unavailable"
              body={error ?? "Request failed."}
            />
          ) : traceDetail ? (
            <TraceWorkspace
              accessState={accessState}
              activePanel={activePanel}
              artifactDetail={artifactDetail}
              artifactState={artifactState}
              detail={traceDetail}
              onOpenArtifact={() => void openArtifactAccess()}
              onPanelChange={setActivePanel}
              onSelectArtifact={selectArtifact}
              onSelectStage={selectStage}
              selectedArtifact={selectedArtifact}
              selectedArtifactId={selectedArtifactId}
              selectedStage={selectedStage}
              selectedStageId={selectedStageId}
            />
          ) : null}
        </section>
      </div>
    </main>
  );
}

function TraceWorkspace({
  accessState,
  activePanel,
  artifactDetail,
  artifactState,
  detail,
  onOpenArtifact,
  onPanelChange,
  onSelectArtifact,
  onSelectStage,
  selectedArtifact,
  selectedArtifactId,
  selectedStage,
  selectedStageId,
}: {
  accessState: "idle" | "loading" | "error";
  activePanel: Panel;
  artifactDetail: ArtifactDetailView | null;
  artifactState: "idle" | "loading" | "error";
  detail: TraceDetailView;
  onOpenArtifact: () => void;
  onPanelChange: (panel: Panel) => void;
  onSelectArtifact: (artifactId: string) => void;
  onSelectStage: (stageId: string) => void;
  selectedArtifact: ArtifactSummaryView | null;
  selectedArtifactId: string | null;
  selectedStage: StageView | null;
  selectedStageId: string | null;
}) {
  return (
    <div className="flex min-h-[780px] flex-col">
      <div className="border-b border-[#d8ded7] p-4">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={detail.summary.status} />
              <StatusBadge status={detail.replay_status.status} />
            </div>
            <h2 className="mt-3 break-all font-mono text-xl font-semibold tracking-normal">
              {detail.summary.run_id}
            </h2>
            <p className="mt-2 text-sm text-[#42534b]">
              {detail.summary.document_filename} / {detail.pipeline.engine_name}{" "}
              {detail.pipeline.engine_version}
            </p>
          </div>
          <div className="grid min-w-[280px] grid-cols-2 gap-2 text-sm">
            <Metric
              label="Started"
              value={formatDateTime(detail.summary.started_at)}
            />
            <Metric
              label="Duration"
              value={formatDuration(detail.summary.duration_ms)}
            />
            <Metric label="Fields" value={detail.fields.length.toString()} />
            <Metric
              label="Lineage Edges"
              value={detail.lineage.edges.length.toString()}
            />
          </div>
        </div>
        {detail.replay_status.status !== "complete" ? (
          <div className="mt-4 border border-[#d6a849] bg-[#fff8df] p-3 text-sm text-[#5d4212]">
            {detail.replay_status.reason ?? "Replay is partial."}
            {detail.replay_status.missing_artifact_ids.length > 0
              ? ` Missing: ${detail.replay_status.missing_artifact_ids.join(", ")}`
              : ""}
          </div>
        ) : null}
      </div>

      <div className="grid min-h-0 flex-1 xl:grid-cols-[minmax(0,1fr)_340px]">
        <div className="min-w-0">
          <nav className="flex flex-wrap gap-2 border-b border-[#d8ded7] p-3">
            {(
              ["overview", "artifacts", "extraction", "lineage"] as Panel[]
            ).map((panel) => (
              <button
                className={`h-9 border px-3 text-sm font-semibold capitalize ${
                  activePanel === panel
                    ? "border-[#276749] bg-[#276749] text-white"
                    : "border-[#b8c3bc] bg-white text-[#26352f]"
                }`}
                key={panel}
                onClick={() => onPanelChange(panel)}
                type="button"
              >
                {panel}
              </button>
            ))}
          </nav>
          <div className="p-4">
            {activePanel === "overview" ? (
              <OverviewPanel
                detail={detail}
                onSelectStage={onSelectStage}
                selectedStageId={selectedStageId}
              />
            ) : null}
            {activePanel === "artifacts" ? (
              <ArtifactsPanel
                artifacts={detail.artifacts}
                onSelectArtifact={onSelectArtifact}
                selectedArtifactId={selectedArtifactId}
              />
            ) : null}
            {activePanel === "extraction" ? (
              <ExtractionPanel
                boxes={detail.boxes}
                fields={detail.fields}
                tables={detail.tables}
              />
            ) : null}
            {activePanel === "lineage" ? (
              <LineagePanel detail={detail} />
            ) : null}
          </div>
        </div>

        <aside className="border-t border-[#d8ded7] bg-[#fbfcfa] p-4 xl:border-l xl:border-t-0">
          <Inspector
            accessState={accessState}
            artifactDetail={artifactDetail}
            artifactState={artifactState}
            detail={detail}
            onOpenArtifact={onOpenArtifact}
            selectedArtifact={selectedArtifact}
            selectedStage={selectedStage}
          />
        </aside>
      </div>
    </div>
  );
}

function OverviewPanel({
  detail,
  onSelectStage,
  selectedStageId,
}: {
  detail: TraceDetailView;
  onSelectStage: (stageId: string) => void;
  selectedStageId: string | null;
}) {
  return (
    <div className="space-y-4">
      <div className="overflow-x-auto">
        <table className="min-w-full border-collapse text-sm">
          <thead>
            <tr className="border-b border-[#d8ded7] text-left text-xs uppercase tracking-normal text-[#60726a]">
              <th className="py-2 pr-3 font-semibold">Order</th>
              <th className="py-2 pr-3 font-semibold">Stage</th>
              <th className="py-2 pr-3 font-semibold">Status</th>
              <th className="py-2 pr-3 font-semibold">Duration</th>
              <th className="py-2 pr-3 font-semibold">Artifacts</th>
              <th className="py-2 pr-3 font-semibold">Parents</th>
            </tr>
          </thead>
          <tbody>
            {detail.stages.map((stage) => (
              <tr
                className={`border-b border-[#edf0ec] ${
                  stage.stage_id === selectedStageId ? "bg-[#e9f5ef]" : ""
                }`}
                key={stage.stage_id}
              >
                <td className="py-3 pr-3 font-mono text-xs">{stage.order}</td>
                <td className="py-3 pr-3">
                  <button
                    className="break-all text-left font-mono text-sm font-semibold text-[#1f5b43]"
                    onClick={() => onSelectStage(stage.stage_id)}
                    type="button"
                  >
                    {stage.stage_id}
                  </button>
                  <p className="mt-1 text-xs text-[#60726a]">
                    {stage.stage_type}
                  </p>
                </td>
                <td className="py-3 pr-3">
                  <StatusBadge status={stage.status} />
                </td>
                <td className="py-3 pr-3">
                  {formatDuration(stage.duration_ms)}
                </td>
                <td className="py-3 pr-3">{stageArtifacts(stage)}</td>
                <td className="py-3 pr-3 text-xs text-[#60726a]">
                  {stage.parent_stage_ids.length > 0
                    ? stage.parent_stage_ids.join(", ")
                    : "Root"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <MessagesPanel detail={detail} />
    </div>
  );
}

function ArtifactsPanel({
  artifacts,
  onSelectArtifact,
  selectedArtifactId,
}: {
  artifacts: ArtifactSummaryView[];
  onSelectArtifact: (artifactId: string) => void;
  selectedArtifactId: string | null;
}) {
  if (artifacts.length === 0) {
    return (
      <EmptyState
        title="No artifacts"
        body="This run has no cataloged artifacts."
      />
    );
  }
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full border-collapse text-sm">
        <thead>
          <tr className="border-b border-[#d8ded7] text-left text-xs uppercase tracking-normal text-[#60726a]">
            <th className="py-2 pr-3 font-semibold">Artifact</th>
            <th className="py-2 pr-3 font-semibold">Type</th>
            <th className="py-2 pr-3 font-semibold">Size</th>
            <th className="py-2 pr-3 font-semibold">Lineage</th>
            <th className="py-2 pr-3 font-semibold">Producer</th>
          </tr>
        </thead>
        <tbody>
          {artifacts.map((artifact) => (
            <tr
              className={`border-b border-[#edf0ec] ${
                artifact.artifact_id === selectedArtifactId
                  ? "bg-[#e9f5ef]"
                  : ""
              }`}
              key={artifact.artifact_id}
            >
              <td className="py-3 pr-3">
                <button
                  className="break-all text-left font-mono text-sm font-semibold text-[#1f5b43]"
                  onClick={() => onSelectArtifact(artifact.artifact_id)}
                  type="button"
                >
                  {artifact.artifact_id}
                </button>
                <p className="mt-1 text-xs text-[#60726a]">
                  {artifactLabel(artifact)}
                </p>
              </td>
              <td className="py-3 pr-3">{artifact.content_type}</td>
              <td className="py-3 pr-3">{formatBytes(artifact.byte_size)}</td>
              <td className="py-3 pr-3">
                {artifact.parent_count} parent / {artifact.child_count} child
              </td>
              <td className="py-3 pr-3 text-xs text-[#60726a]">
                {artifact.producer_type} {artifact.producer_version}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ExtractionPanel({
  boxes,
  fields,
  tables,
}: {
  boxes: BoxView[];
  fields: FieldView[];
  tables: TableView[];
}) {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <div>
        <SectionTitle count={fields.length} title="Fields" />
        <div className="divide-y divide-[#e3e7e2] border border-[#d8ded7]">
          {fields.map((field) => (
            <div className="p-3" key={field.field_id}>
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="truncate font-semibold">{field.field_label}</p>
                  <p className="mt-1 break-all font-mono text-xs text-[#60726a]">
                    {field.field_key}
                  </p>
                </div>
                <span className="text-sm text-[#42534b]">
                  {confidenceLabel(field.confidence)}
                </span>
              </div>
              <p className="mt-2 break-words text-sm">
                {field.value_text ?? "No value"}
              </p>
              <p className="mt-1 text-xs text-[#60726a]">
                Page {field.page_id ?? "n/a"} / box {field.bbox_id ?? "n/a"}
              </p>
            </div>
          ))}
          {fields.length === 0 ? (
            <EmptyState title="No fields" body="No fields stored." />
          ) : null}
        </div>
      </div>
      <div className="space-y-4">
        <div>
          <SectionTitle count={boxes.length} title="Boxes" />
          <div className="divide-y divide-[#e3e7e2] border border-[#d8ded7]">
            {boxes.slice(0, 8).map((box) => (
              <div className="p-3 text-sm" key={box.box_id}>
                <p className="font-mono font-semibold">
                  {shortId(box.box_id, 18)}
                </p>
                <p className="mt-1 text-[#60726a]">
                  {box.kind} / page {box.page_id} /{" "}
                  {confidenceLabel(box.confidence)}
                </p>
                <p className="mt-1 text-xs text-[#60726a]">
                  x {box.x.toFixed(3)}, y {box.y.toFixed(3)}, w{" "}
                  {box.width.toFixed(3)}, h {box.height.toFixed(3)}
                </p>
              </div>
            ))}
            {boxes.length === 0 ? (
              <EmptyState title="No boxes" body="No boxes stored." />
            ) : null}
          </div>
        </div>
        <div>
          <SectionTitle count={tables.length} title="Tables" />
          <div className="divide-y divide-[#e3e7e2] border border-[#d8ded7]">
            {tables.map((table) => (
              <div className="p-3 text-sm" key={table.table_id}>
                <p className="font-mono font-semibold">{table.table_id}</p>
                <p className="mt-1 text-[#60726a]">
                  {table.row_count} rows / {table.column_count} columns / page{" "}
                  {table.page_id}
                </p>
                <p className="mt-1 break-all text-xs text-[#60726a]">
                  Cells artifact: {table.cells_artifact_id ?? "not stored"}
                </p>
              </div>
            ))}
            {tables.length === 0 ? (
              <EmptyState
                title="No tables"
                body="No table extraction stored."
              />
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
}

function LineagePanel({ detail }: { detail: TraceDetailView }) {
  const nodeIds = new Set(detail.lineage.nodes.map((node) => node.artifact_id));
  return (
    <div className="space-y-4">
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {detail.lineage.nodes.map((node) => (
          <div
            className="border border-[#d8ded7] bg-[#fbfcfa] p-3"
            key={node.artifact_id}
          >
            <p className="break-all font-mono text-sm font-semibold">
              {node.artifact_id}
            </p>
            <p className="mt-2 text-sm text-[#42534b]">{node.kind}</p>
            <p className="mt-1 text-xs text-[#60726a]">
              {node.logical_role ?? "artifact"} /{" "}
              {node.retained ? "retained" : "expired"}
            </p>
          </div>
        ))}
      </div>
      <div className="border border-[#d8ded7]">
        {detail.lineage.edges.map((edge) => (
          <LineageEdge
            edge={edge}
            key={`${edge.parent_artifact_id}-${edge.child_artifact_id}`}
          />
        ))}
        {detail.lineage.edges.length === 0 ? (
          <EmptyState
            title="No lineage edges"
            body={`Known nodes: ${nodeIds.size}`}
          />
        ) : null}
      </div>
    </div>
  );
}

function Inspector({
  accessState,
  artifactDetail,
  artifactState,
  detail,
  onOpenArtifact,
  selectedArtifact,
  selectedStage,
}: {
  accessState: "idle" | "loading" | "error";
  artifactDetail: ArtifactDetailView | null;
  artifactState: "idle" | "loading" | "error";
  detail: TraceDetailView;
  onOpenArtifact: () => void;
  selectedArtifact: ArtifactSummaryView | null;
  selectedStage: StageView | null;
}) {
  return (
    <div className="space-y-4">
      <section>
        <h3 className="text-sm font-semibold uppercase tracking-normal text-[#60726a]">
          Selection
        </h3>
        {selectedStage ? (
          <div className="mt-2 border border-[#d8ded7] bg-white p-3">
            <p className="break-all font-mono text-sm font-semibold">
              {selectedStage.stage_id}
            </p>
            <p className="mt-2 text-sm text-[#42534b]">
              {selectedStage.stage_type} /{" "}
              {selectedStage.provider ?? "internal"}
            </p>
            <p className="mt-1 text-sm text-[#42534b]">
              {formatDuration(selectedStage.duration_ms)}
            </p>
            <KeyValue data={selectedStage.metadata} />
          </div>
        ) : (
          <p className="mt-2 text-sm text-[#60726a]">No stage selected.</p>
        )}
      </section>

      <section>
        <h3 className="text-sm font-semibold uppercase tracking-normal text-[#60726a]">
          Artifact
        </h3>
        {selectedArtifact ? (
          <div className="mt-2 border border-[#d8ded7] bg-white p-3">
            <p className="break-all font-mono text-sm font-semibold">
              {selectedArtifact.artifact_id}
            </p>
            <p className="mt-2 text-sm text-[#42534b]">
              {artifactLabel(selectedArtifact)}
            </p>
            <p className="mt-1 text-xs text-[#60726a]">
              {selectedArtifact.checksum} / v{selectedArtifact.artifact_version}
            </p>
            <button
              className="mt-3 h-9 w-full border border-[#276749] bg-[#276749] px-3 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50"
              disabled={accessState === "loading" || !selectedArtifact.retained}
              onClick={onOpenArtifact}
              type="button"
            >
              {accessState === "loading" ? "Preparing URL" : "Open Signed URL"}
            </button>
            <p className="mt-2 text-xs text-[#60726a]">
              {artifactState === "loading"
                ? "Loading artifact lineage."
                : `${artifactDetail?.lineage.edges.length ?? 0} lineage edges loaded.`}
            </p>
          </div>
        ) : (
          <p className="mt-2 text-sm text-[#60726a]">
            Select an artifact to inspect access.
          </p>
        )}
      </section>

      <section>
        <h3 className="text-sm font-semibold uppercase tracking-normal text-[#60726a]">
          Pipeline
        </h3>
        <div className="mt-2 border border-[#d8ded7] bg-white p-3 text-sm">
          <p>{detail.pipeline.name ?? "Unnamed pipeline"}</p>
          <p className="mt-1 text-[#60726a]">
            {detail.pipeline.version_key ?? "No version key"}
          </p>
          <p className="mt-1 break-all text-[#60726a]">
            Prompt {detail.pipeline.prompt_version_id ?? "unversioned"}
          </p>
          <p className="mt-1 break-all text-[#60726a]">
            Schema {detail.pipeline.schema_version_id ?? "unversioned"}
          </p>
        </div>
      </section>
    </div>
  );
}

function MessagesPanel({ detail }: { detail: TraceDetailView }) {
  const entries = [
    ...detail.warnings.map((warning) => ({ tone: "warning", text: warning })),
    ...detail.errors.map((entry) => ({
      tone: "danger",
      text: JSON.stringify(entry),
    })),
  ];
  if (entries.length === 0) {
    return (
      <div className="border border-[#d8ded7] bg-[#fbfcfa] p-3 text-sm text-[#42534b]">
        No trace warnings or errors were recorded.
      </div>
    );
  }
  return (
    <div className="divide-y divide-[#e3e7e2] border border-[#d8ded7]">
      {entries.map((entry, index) => (
        <div className="p-3 text-sm" key={`${entry.tone}-${index}`}>
          <StatusBadge status={entry.tone} />
          <p className="mt-2 break-words text-[#42534b]">{entry.text}</p>
        </div>
      ))}
    </div>
  );
}

function LineageEdge({ edge }: { edge: LineageEdgeView }) {
  return (
    <div className="grid gap-2 border-b border-[#edf0ec] p-3 text-sm last:border-b-0 md:grid-cols-[minmax(0,1fr)_120px_minmax(0,1fr)]">
      <p className="break-all font-mono">{edge.parent_artifact_id}</p>
      <p className="text-[#60726a]">{edge.relationship}</p>
      <p className="break-all font-mono">{edge.child_artifact_id}</p>
      {edge.producing_stage_id || edge.consuming_stage_id ? (
        <p className="md:col-span-3 text-xs text-[#60726a]">
          Producer {edge.producing_stage_id ?? "n/a"} / consumer{" "}
          {edge.consuming_stage_id ?? "n/a"}
        </p>
      ) : null}
    </div>
  );
}

function FilterInput({
  label,
  onChange,
  placeholder,
  value,
}: {
  label: string;
  onChange: (value: string) => void;
  placeholder: string;
  value: string;
}) {
  return (
    <label className="block text-xs font-semibold uppercase tracking-normal text-[#60726a]">
      {label}
      <input
        className="mt-1 h-9 w-full border border-[#b8c3bc] bg-white px-2 text-sm font-normal normal-case text-[#17211d] outline-none focus:border-[#276749]"
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        value={value}
      />
    </label>
  );
}

function SectionTitle({ count, title }: { count: number; title: string }) {
  return (
    <div className="mb-2 flex items-center justify-between">
      <h3 className="text-sm font-semibold uppercase tracking-normal text-[#60726a]">
        {title}
      </h3>
      <span className="font-mono text-xs text-[#60726a]">{count}</span>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="border border-[#d8ded7] bg-[#fbfcfa] px-3 py-2">
      <p className="text-xs font-semibold uppercase tracking-normal text-[#60726a]">
        {label}
      </p>
      <p className="mt-1 truncate font-mono text-sm text-[#17211d]">{value}</p>
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const tone = statusTone(status);
  const classes = {
    danger: "border-[#c95042] bg-[#fff0ed] text-[#8c2f25]",
    info: "border-[#4f7eac] bg-[#eef6ff] text-[#24547d]",
    neutral: "border-[#9aa9a2] bg-[#f7f8f5] text-[#42534b]",
    success: "border-[#4f946b] bg-[#edf8f1] text-[#276749]",
    warning: "border-[#d6a849] bg-[#fff8df] text-[#725113]",
  }[tone];
  return (
    <span
      className={`inline-flex h-7 items-center border px-2 text-xs font-semibold ${classes}`}
    >
      {status}
    </span>
  );
}

function EmptyState({ body, title }: { body: string; title: string }) {
  return (
    <div className="p-6">
      <p className="text-sm font-semibold text-[#17211d]">{title}</p>
      <p className="mt-1 text-sm text-[#60726a]">{body}</p>
    </div>
  );
}

function KeyValue({ data }: { data: Record<string, unknown> }) {
  const entries = Object.entries(data);
  if (entries.length === 0) {
    return null;
  }
  return (
    <dl className="mt-3 space-y-2 text-xs">
      {entries.slice(0, 6).map(([key, value]) => (
        <div className="grid grid-cols-[96px_minmax(0,1fr)] gap-2" key={key}>
          <dt className="truncate text-[#60726a]">{key}</dt>
          <dd className="break-words font-mono text-[#42534b]">
            {String(value)}
          </dd>
        </div>
      ))}
    </dl>
  );
}

async function requestJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { cache: "no-store" });
  if (!response.ok) {
    let body: ApiErrorEnvelope | null = null;
    try {
      body = (await response.json()) as ApiErrorEnvelope;
    } catch {
      body = null;
    }
    const error =
      body?.detail?.error?.message ??
      body?.error?.message ??
      `Request failed with ${response.status}`;
    throw new Error(error);
  }
  return (await response.json()) as T;
}

function errorMessage(caught: unknown): string {
  return caught instanceof Error ? caught.message : "Request failed.";
}
