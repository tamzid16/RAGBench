"use client";

export default function GlobalError({ error, reset }: { error: Error; reset: () => void }) {
  return <div className="page">
    <section className="card section" role="alert">
      <h2>Something went wrong</h2>
      <p className="muted">{error.message || "The requested view could not be loaded."}</p>
      <button type="button" className="button" onClick={reset}>Try again</button>
    </section>
  </div>;
}
