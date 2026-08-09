import ExperimentsClient from "./experiments-client";

type ExperimentsPageProps = {
  params: Promise<{
    projectId: string;
  }>;
  searchParams?: Promise<{
    experimentId?: string;
    baselineRunId?: string;
    candidateRunId?: string;
  }>;
};

export default async function ExperimentsPage({
  params,
  searchParams,
}: ExperimentsPageProps) {
  const { projectId } = await params;
  const resolvedSearchParams = searchParams ? await searchParams : {};

  return (
    <ExperimentsClient
      initialBaselineRunId={resolvedSearchParams.baselineRunId ?? null}
      initialCandidateRunId={resolvedSearchParams.candidateRunId ?? null}
      initialExperimentId={resolvedSearchParams.experimentId ?? null}
      projectId={projectId}
    />
  );
}
