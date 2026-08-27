"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Waypoints } from "lucide-react";

import { api, fmt, ms } from "@/lib";
import type { ExperimentRunDetail } from "@/types";
import { StatusBadge } from "@/components/StatusBadge";
import { Topbar } from "@/components/Topbar";

export default function Trace() {
  const { id } = useParams<{ id: string }>();
  const [run, setRun] = useState<ExperimentRunDetail | null>(null);
  const [active, setActive] = useState(0);
  const [error, setError] = useState("");

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    let cancelled = false;
    const load = async () => {
      try {
        const result = await api<ExperimentRunDetail>(`/experiments/${id}`);
        if (cancelled) return;
        setRun(result); setError("");
        if (["queued", "claimed", "running"].includes(result.status)) timer = setTimeout(load, 1000);
      } catch (reason) {
        if (!cancelled) {
          setError((reason as Error).message);
          timer = setTimeout(load, 2000);
        }
      }
    };
    void load();
    return () => { cancelled = true; if (timer) clearTimeout(timer); };
  }, [id]);

  const answer = run?.answers?.[active];
  return <>
    <Topbar title={run?.name ?? "Experiment trace"} subtitle="Inspect candidates, reranked order, final context, answer, and metric evidence." />
    <div className="page">
      {error && <div className="notice error" role="alert">{error}</div>}
      {run && <div className="notice trace-status">Run status: <StatusBadge status={run.status} /> · {run.config.retrieval.strategy} · top-k {run.config.retrieval.top_k} · chunk {run.config.chunking.size}{run.progress_total ? ` · ${run.progress_current}/${run.progress_total} questions` : ""}</div>}
      {run?.error && <div className="notice error" role="alert">{run.error}</div>}
      {!run ? <div className="empty" role="status">Loading run…</div> : run.status !== "completed" ? <div className="card empty" role="status">Experiment {run.status}. {run.status === "running" ? `Processed ${run.progress_current} of ${run.progress_total} questions.` : "Waiting for execution."}</div> : <div className="trace">
        <section className="card trace-list" aria-label="Evaluation questions">{run.answers.map((item, index) => <button type="button" key={item.id} className={index === active ? "trace-item active" : "trace-item"} onClick={() => setActive(index)}><b>Question {index + 1}</b><span>{item.query}</span></button>)}</section>
        {answer ? <section className="card trace-panel">
          <div className="section-head"><div><h2>Question trace</h2><p>{answer.query}</p></div><Waypoints size={17} aria-hidden="true" /></div>
          <div className="metric-strip"><Mini label="Hit rate" value={fmt(answer.metrics.hit_rate as number | null | undefined)} /><Mini label="MRR" value={fmt(answer.metrics.mrr as number | null | undefined)} /><Mini label="Answer score" value={fmt(answer.metrics.answer_similarity as number | null | undefined)} /><Mini label="Grounded*" value={fmt(answer.metrics.groundedness_heuristic as number | null | undefined)} /><Mini label="Latency" value={ms(answer.latency_ms)} /><Mini label="Prompt tokens" value={answer.prompt_tokens == null ? "—" : String(answer.prompt_tokens)} /><Mini label="Completion tokens" value={answer.completion_tokens == null ? "—" : String(answer.completion_tokens)} /></div>
          <h3>Retrieved chunks</h3>
          {answer.retrieved.length ? answer.retrieved.map((result) => <article className="chunk" key={result.chunk_id}><div className="chunk-head"><span><strong>#{result.rank}</strong> {result.document_name} · chars {result.start_char}–{result.end_char}</span><span>pre #{result.pre_rerank_rank ?? "—"} → final #{result.rank} · score {fmt(result.score)} · vec {fmt(result.vector_score)} · bm25 {fmt(result.bm25_score)} · rerank {fmt(result.rerank_score)}</span></div><p>{result.text}</p></article>) : <div className="empty">No chunks passed the retrieval threshold.</div>}
          <h3 className="section-spacer">Final context</h3><div className="code">{answer.final_context || "No context was supplied."}</div>
          <h3 className="section-spacer">Generated answer</h3><p>{answer.answer}</p>
          <h3>Expected answer</h3><p>{answer.expected_answer || "No reference answer supplied."}</p>
          <div className="notice info-note"><b>*Heuristic metric.</b> Groundedness, context utilization, and answer relevance are transparent lexical diagnostics, not semantic guarantees.</div>
        </section> : <section className="card empty">This completed run has no persisted answers.</section>}
      </div>}
    </div>
  </>;
}

function Mini({ label, value }: { label: string; value: string }) {
  return <div className="metric-mini"><span>{label}</span><b>{value}</b></div>;
}
