export default function Home() {
  return (
    <main className="min-h-screen bg-slate-50 text-slate-950">
      <section className="mx-auto flex min-h-screen max-w-5xl flex-col justify-center px-6 py-16">
        <p className="text-sm font-semibold uppercase tracking-wide text-slate-500">
          DocScope Foundation
        </p>
        <h1 className="mt-4 text-4xl font-semibold tracking-normal text-slate-950">
          Observability for Document AI.
        </h1>
        <p className="mt-4 max-w-2xl text-base leading-7 text-slate-700">
          P01 provides the executable shell only: service health, local tooling,
          migration baseline, and quality gates. Product workflows begin in
          later approved phases.
        </p>
      </section>
    </main>
  );
}
