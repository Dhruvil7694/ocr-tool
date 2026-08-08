import Link from "next/link";

export default function Home() {
  return (
    <main className="min-h-screen bg-[#f6f7f4] text-[#17211d]">
      <section className="mx-auto flex min-h-screen max-w-5xl flex-col justify-center px-6 py-16">
        <p className="text-sm font-semibold uppercase tracking-normal text-[#60726a]">
          DocScope
        </p>
        <h1 className="mt-4 text-4xl font-semibold tracking-normal text-[#17211d]">
          Observability for Document AI.
        </h1>
        <p className="mt-4 max-w-2xl text-base leading-7 text-[#42534b]">
          Open the trace and artifact explorer for a project-scoped view of OCR
          runs, replay status, extracted evidence, and artifact lineage.
        </p>
        <Link
          className="mt-8 inline-flex h-11 w-fit items-center border border-[#276749] bg-[#276749] px-4 text-sm font-semibold text-white"
          href="/projects/project_p07_test/traces"
        >
          Open Trace Explorer
        </Link>
      </section>
    </main>
  );
}
