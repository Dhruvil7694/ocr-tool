import TraceExplorerClient from "./trace-explorer-client";

type TraceExplorerPageProps = {
  params: Promise<{
    projectId: string;
  }>;
  searchParams?: Promise<{
    runId?: string;
    stageId?: string;
    artifactId?: string;
  }>;
};

export default async function TraceExplorerPage({
  params,
  searchParams,
}: TraceExplorerPageProps) {
  const { projectId } = await params;
  const resolvedSearchParams = searchParams ? await searchParams : {};

  return (
    <TraceExplorerClient
      initialArtifactId={resolvedSearchParams.artifactId ?? null}
      initialRunId={resolvedSearchParams.runId ?? null}
      initialStageId={resolvedSearchParams.stageId ?? null}
      projectId={projectId}
    />
  );
}
