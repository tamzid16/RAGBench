"use client";

import { useEffect, useMemo, useState } from "react";
import { GitCompareArrows, TrendingUp } from "lucide-react";

import { api, fmt, ms } from "@/lib";
import type { ExperimentRun } from "@/types";
import { MiniBars } from "@/components/MiniBars";
import { Topbar } from "@/components/Topbar";

const metrics = ["hit_rate", "mrr", "answer_similarity", "groundedness_heuristic", "latency_ms", "indexing_time_ms"] as const;

export default function Compare() {
  const [runs, setRuns] = useState<ExperimentRun[]>([]);
  const [ids, setIds] = useState<string[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    api<ExperimentRun[]>("/experiments").then((rows) => {
      const completed = rows.filter((run) => run.status === "completed");
      setRuns(completed);
      if (completed.length >= 2) {
        const datasetId = completed[0].dataset_id;
        setIds(completed.filter((run) => run.dataset_id === datasetId).slice(0, 2).map((run) => run.id));
      }
    }).catch((reason: Error) => setError(reason.message));
  }, []);

  const selected = useMemo(() => ids.map((id) => runs.find((run) => run.id === id)).filter((run): run is ExperimentRun => Boolean(run)), [ids, runs]);
  const selectedDataset = selected[0]?.dataset_id;

  function toggle(id: string) {
    const candidate = runs.find((run) => run.id === id);
    if (!candidate) return;
    setIds((current) => {
      if (current.includes(id)) return current.filter((value) => value !== id);
      const currentDataset = runs.find((run) => run.id === current[0])?.dataset_id;
      if (currentDataset && candidate.dataset_id !== currentDataset) return [id];
      return current.length < 4 ? [...current, id] : current;
    });
  }

  return <>
    <Topbar title="Compare runs" subtitle="Put retrieval quality, answer scores, and latency next to the configuration that produced them." />
    <div className="page">
      {error && <div className="notice error" role="alert">{error}</div>}
      <section className="card section">
        <div className="section-head"><div><h2>Select up to four completed runs</h2><p>RAGBench only compares runs from the same dataset to avoid invalid conclusions.</p></div><GitCompareArrows size={17} aria-hidden="true" /></div>
        {runs.length ? <div className="action-row">{runs.map((run) => {
          const incompatible = Boolean(selectedDataset && run.dataset_id !== selectedDataset && !ids.includes(run.id));
          return <button type="button" key={run.id} onClick={() => toggle(run.id)} disabled={incompatible} className={ids.includes(run.id) ? "button" : "button secondary"}>{run.name}</button>;
        })}</div> : <div className="empty">Complete at least two runs on one dataset to compare them.</div>}
      </section>
      {selected.length >= 2 ? <>
        <section className="card section">
          <div className="section-head"><div><h2>Configuration vs outcome</h2><p>Heuristic metrics are named explicitly; retrieval metrics require relevance labels.</p></div></div>
          <div className="table-wrap"><table className="compare-table"><thead><tr><th>Variable</th>{selected.map((run) => <th key={run.id}>{run.name}</th>)}</tr></thead><tbody><Row label="Chunk size" values={selected.map((run) => run.config.chunking.size)} /><Row label="Overlap" values={selected.map((run) => run.config.chunking.overlap)} /><Row label="Retrieval" values={selected.map((run) => run.config.retrieval.strategy)} /><Row label="Top K" values={selected.map((run) => run.config.retrieval.top_k)} /><Row label="Reranking" values={selected.map((run) => run.config.reranking.enabled ? "enabled" : "disabled")} />{metrics.map((metric) => <Row key={metric} label={metric.replaceAll("_", " ")} values={selected.map((run) => metric.includes("latency") || metric.includes("time") ? ms(run.aggregate_metrics?.[metric] as number | null | undefined) : fmt(run.aggregate_metrics?.[metric] as number | null | undefined))} />)}</tbody></table></div>
        </section>
        <div className="grid two">
          <section className="card section"><div className="section-head"><div><h2>Hit rate</h2><p>Question-level retrieval success where labels exist</p></div><TrendingUp size={17} aria-hidden="true" /></div>{selected.every((run) => run.aggregate_metrics?.hit_rate != null) ? <MiniBars values={selected.map((run) => Number(run.aggregate_metrics?.hit_rate) * 100)} labels={selected.map((run) => run.name.slice(0, 10))} /> : <div className="empty">Hit rate is unavailable because one or more runs do not have relevance labels.</div>}</section>
          <section className="card section"><div className="section-head"><div><h2>Latency</h2><p>Mean end-to-end question latency</p></div></div><MiniBars values={selected.map((run) => Number(run.aggregate_metrics?.latency_ms ?? 0))} labels={selected.map((run) => run.name.slice(0, 10))} /></section>
        </div>
      </> : <div className="card empty">Select at least two completed runs from the same dataset.</div>}
    </div>
  </>;
}

function Row({ label, values }: { label: string; values: (string | number)[] }) {
  return <tr><td>{label}</td>{values.map((value, index) => <td key={`${label}-${index}`}><strong>{value}</strong></td>)}</tr>;
}
