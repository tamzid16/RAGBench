"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Activity, Database, FileText, Gauge, Target, Timer } from "lucide-react";

import { api, fmt, ms } from "@/lib";
import type { ExperimentRun } from "@/types";
import { MetricCard } from "@/components/MetricCard";
import { MiniBars } from "@/components/MiniBars";
import { StatusBadge } from "@/components/StatusBadge";
import { Topbar } from "@/components/Topbar";

type Dashboard = {
  datasets: number;
  documents: number;
  questions: number;
  runs: number;
  completed_runs: number;
  avg_hit_rate: number | null;
  avg_latency_ms: number | null;
  recent_runs: ExperimentRun[];
};

export default function Home() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Dashboard>("/dashboard").then(setData).catch((reason: Error) => setError(reason.message));
  }, []);

  const qualityRuns = useMemo(
    () => (data?.recent_runs ?? [])
      .filter((run) => run.status === "completed" && run.aggregate_metrics?.hit_rate != null)
      .slice()
      .reverse(),
    [data],
  );

  return <>
    <Topbar title="Evaluation overview" subtitle="Measure retrieval quality, generation behavior, and latency across reproducible RAG runs." />
    <div className="hero">
      <span className="hero-kicker">Retrieval engineering workspace</span>
      <h2>Stop tuning RAG pipelines by intuition.</h2>
      <p>RAGBench turns chunking, retrieval, reranking, generation, and evaluation into explicit experiment variables—with trace-level evidence for every score.</p>
      <div className="hero-actions">
        <Link className="button" href="/experiments">Run an experiment</Link>
        <Link className="button secondary" href="/datasets">Open datasets</Link>
      </div>
    </div>
    <div className="page page-tight-top">
      {error && <div className="notice error" role="alert">{error}</div>}
      <div className="grid kpis">
        <MetricCard label="Datasets" value={String(data?.datasets ?? 0)} hint={`${data?.documents ?? 0} source documents`} icon={Database} />
        <MetricCard label="Experiment runs" value={String(data?.runs ?? 0)} hint={`${data?.completed_runs ?? 0} completed`} icon={Activity} />
        <MetricCard label="Average hit rate" value={data?.avg_hit_rate == null ? "—" : `${fmt(data.avg_hit_rate * 100, 1)}%`} hint="for runs with relevance labels" icon={Target} />
        <MetricCard label="Average latency" value={ms(data?.avg_latency_ms)} hint="retrieval + rerank + generation" icon={Timer} />
      </div>
      <div className="grid two">
        <section className="card section">
          <div className="section-head"><div><h2>Recent experiment quality</h2><p>Hit rate from completed, labeled runs only</p></div><Gauge size={17} aria-hidden="true" /></div>
          {qualityRuns.length
            ? <MiniBars values={qualityRuns.map((run) => Number(run.aggregate_metrics?.hit_rate ?? 0))} labels={qualityRuns.map((run) => run.name.slice(0, 8))} />
            : <div className="empty">Run a labeled experiment to populate quality history.</div>}
        </section>
        <section className="card section">
          <div className="section-head"><div><h2>Recent runs</h2><p>Configuration snapshots are immutable per run</p></div><FileText size={17} aria-hidden="true" /></div>
          {data?.recent_runs?.length ? <div className="table-wrap"><table><thead><tr><th>Run</th><th>Status</th><th>Hit</th></tr></thead><tbody>{data.recent_runs.slice(0, 6).map((run) => <tr key={run.id}><td><Link className="run-link" href={`/trace/${run.id}`}>{run.name}</Link></td><td><StatusBadge status={run.status} /></td><td>{fmt(run.aggregate_metrics?.hit_rate as number | null | undefined)}</td></tr>)}</tbody></table></div> : <div className="empty">No experiment runs yet.</div>}
        </section>
      </div>
    </div>
  </>;
}
