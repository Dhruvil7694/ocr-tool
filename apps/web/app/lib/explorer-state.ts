import type {
  ArtifactSummaryView,
  StageView,
  TraceSummary,
} from "./explorer-types";

export type Tone = "neutral" | "success" | "warning" | "danger" | "info";

export function statusTone(status: string): Tone {
  const normalized = status.toLowerCase();
  if (normalized === "succeeded" || normalized === "complete") {
    return "success";
  }
  if (normalized === "failed" || normalized === "error") {
    return "danger";
  }
  if (normalized === "partial" || normalized === "running") {
    return "warning";
  }
  if (normalized === "pending") {
    return "info";
  }
  return "neutral";
}

export function formatDateTime(value: string | null): string {
  if (!value) {
    return "Not recorded";
  }
  const date = new Date(value);
  if (Number.isNaN(date.valueOf())) {
    return value;
  }
  return new Intl.DateTimeFormat("en", {
    dateStyle: "medium",
    timeStyle: "medium",
  }).format(date);
}

export function formatDuration(milliseconds: number | null): string {
  if (milliseconds === null) {
    return "Not recorded";
  }
  if (milliseconds < 1000) {
    return `${milliseconds} ms`;
  }
  const seconds = milliseconds / 1000;
  if (seconds < 60) {
    return `${seconds.toFixed(1)} s`;
  }
  const minutes = Math.floor(seconds / 60);
  const remaining = Math.round(seconds % 60);
  return `${minutes} min ${remaining} s`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  const units = ["KB", "MB", "GB", "TB"];
  let value = bytes / 1024;
  let unitIndex = 0;
  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024;
    unitIndex += 1;
  }
  return `${value.toFixed(value >= 10 ? 0 : 1)} ${units[unitIndex]}`;
}

export function shortId(value: string, visible = 10): string {
  if (value.length <= visible + 4) {
    return value;
  }
  return `${value.slice(0, visible)}...${value.slice(-4)}`;
}

export function traceStats(trace: TraceSummary): string {
  return `${trace.artifact_count} artifacts / ${trace.field_count} fields / ${trace.table_count} tables`;
}

export function stageArtifacts(stage: StageView): string {
  return `${stage.input_artifact_ids.length} in / ${stage.output_artifact_ids.length} out`;
}

export function artifactLabel(artifact: ArtifactSummaryView): string {
  return artifact.logical_role
    ? `${artifact.kind} / ${artifact.logical_role}`
    : artifact.kind;
}

export function confidenceLabel(value: number | null): string {
  if (value === null) {
    return "n/a";
  }
  return `${Math.round(value * 100)}%`;
}
