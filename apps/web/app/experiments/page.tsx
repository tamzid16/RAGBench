"use client";

import { useCallback, useEffect, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import Link from "next/link";
import { Beaker, BookmarkPlus, Play, SlidersHorizontal, Trash2 } from "lucide-react";

import { api, fmt, ms } from "@/lib";
import type { Dataset, ExperimentConfig, ExperimentRun, SavedConfiguration } from "@/types";
import { StatusBadge } from "@/components/StatusBadge";
import { Topbar } from "@/components/Topbar";

const initial: ExperimentConfig = {
  name: "Hybrid baseline",
  chunking: { size: 600, overlap: 100 },
  embedding: { model: "sentence-transformers/all-MiniLM-L6-v2", backend: "sentence-transformers" },
  retrieval: { strategy: "hybrid", top_k: 5, similarity_threshold: 0, vector_weight: 0.6, bm25_weight: 0.4 },
  reranking: { enabled: true, model: "cross-encoder/ms-marco-MiniLM-L-6-v2", backend: "cross-encoder", candidate_multiplier: 3 },
  generation: {
    provider: "ollama",
    model: "qwen2.5:7b",
    temperature: 0.1,
    prompt_template: "Answer the question using only the supplied context. Cite evidence as [1], [2], etc.\n\nQuestion: {question}\n\nContext:\n{context}\n\nAnswer:",
  },
};

export default function Experiments() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [datasetId, setDatasetId] = useState("");
  const [config, setConfig] = useState<ExperimentConfig>(initial);
  const [runs, setRuns] = useState<ExperimentRun[]>([]);
  const [saved, setSaved] = useState<SavedConfiguration[]>([]);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [datasetRows, runRows, configRows] = await Promise.all([
        api<Dataset[]>("/datasets"),
        api<ExperimentRun[]>("/experiments"),
        api<SavedConfiguration[]>("/configurations"),
      ]);
      setDatasets(datasetRows); setRuns(runRows); setSaved(configRows);
      setDatasetId((current) => current && datasetRows.some((dataset) => dataset.id === current) ? current : datasetRows[0]?.id ?? "");
      setError("");
    } catch (reason) { setError((reason as Error).message); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const selectedDataset = datasets.find((dataset) => dataset.id === datasetId);
  const datasetReady = Boolean(selectedDataset?.document_count && selectedDataset?.question_count);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!datasetId || !datasetReady) return;
    setBusy(true); setMessage("Starting experiment…"); setError("");
    try {
      const run = await api<ExperimentRun>("/experiments", { method: "POST", body: JSON.stringify({ dataset_id: datasetId, config }) });
      setMessage(`Run ${run.id.slice(0, 8)} queued.`); await load();
    } catch (reason) { setError((reason as Error).message); setMessage(""); }
    finally { setBusy(false); }
  }

  async function deleteRun(run: ExperimentRun) {
    if (["running", "claimed"].includes(run.status)) return;
    if (!window.confirm(`Delete experiment "${run.name}"? This also removes its persisted traces.`)) return;
    setBusy(true); setError("");
    try {
      await api(`/experiments/${run.id}`, { method: "DELETE" });
      setMessage("Experiment deleted.");
      await load();
    } catch (reason) { setError((reason as Error).message); }
    finally { setBusy(false); }
  }

  async function saveConfiguration() {
    setBusy(true); setError("");
    try {
      await api<SavedConfiguration>("/configurations", { method: "POST", body: JSON.stringify({ config }) });
      setMessage("Configuration saved."); await load();
    } catch (reason) { setError((reason as Error).message); }
    finally { setBusy(false); }
  }

  function loadConfiguration(id: string) {
    const item = saved.find((entry) => entry.id === id);
    if (item) { setConfig(structuredClone(item.payload)); setMessage(`Loaded ${item.name}.`); }
  }

  function set(path: string, value: string | number | boolean) {
    setConfig((current) => {
      const next = structuredClone(current) as ExperimentConfig & Record<string, unknown>;
      const keys = path.split(".");
      let cursor: Record<string, unknown> = next;
      for (let index = 0; index < keys.length - 1; index += 1) cursor = cursor[keys[index]] as Record<string, unknown>;
      cursor[keys[keys.length - 1]] = value;
      return next;
    });
  }

  return <>
    <Topbar title="Experiments" subtitle="Change RAG variables deliberately, then compare the retrieval and answer behavior they produce." />
    <div className="page">
      {message && <div className="notice success" role="status">{message}</div>}
      {error && <div className="notice error" role="alert">{error}</div>}
      <div className="grid two">
        <section className="card section">
          <div className="section-head"><div><h2>Experiment configuration</h2><p>Every run stores an immutable configuration snapshot.</p></div><SlidersHorizontal size={17} aria-hidden="true" /></div>
          <form onSubmit={submit} className="grid">
            <div className="grid form-grid">
              <Field label="Dataset"><select className="select" value={datasetId} onChange={(event) => setDatasetId(event.target.value)}>{datasets.map((dataset) => <option key={dataset.id} value={dataset.id}>{dataset.name}</option>)}</select></Field>
              <Field label="Run name"><input className="input" value={config.name} maxLength={120} onChange={(event) => set("name", event.target.value)} /></Field>
              <Field label="Chunk size"><input className="input" type="number" min={100} max={4000} value={config.chunking.size} onChange={(event) => set("chunking.size", Number(event.target.value))} /></Field>
              <Field label="Chunk overlap"><input className="input" type="number" min={0} max={1500} value={config.chunking.overlap} onChange={(event) => set("chunking.overlap", Number(event.target.value))} /></Field>
              <Field label="Retrieval"><select className="select" value={config.retrieval.strategy} onChange={(event) => set("retrieval.strategy", event.target.value)}><option value="hybrid">hybrid</option><option value="vector">vector</option><option value="bm25">bm25</option></select></Field>
              <Field label="Top K"><input className="input" type="number" min={1} max={50} value={config.retrieval.top_k} onChange={(event) => set("retrieval.top_k", Number(event.target.value))} /></Field>
              <Field label="Similarity threshold"><input className="input" step="0.05" min={0} max={1} type="number" value={config.retrieval.similarity_threshold} onChange={(event) => set("retrieval.similarity_threshold", Number(event.target.value))} /></Field>
              <Field label="Temperature"><input className="input" step="0.1" min={0} max={2} type="number" value={config.generation.temperature} onChange={(event) => set("generation.temperature", Number(event.target.value))} /></Field>
              <Field label="Embedding model"><input className="input" value={config.embedding.model} onChange={(event) => set("embedding.model", event.target.value)} /></Field>
              <Field label="LLM"><input className="input" value={config.generation.model} onChange={(event) => set("generation.model", event.target.value)} /></Field>
              <Field label="Reranker"><input className="input" value={config.reranking.model} disabled={!config.reranking.enabled} onChange={(event) => set("reranking.model", event.target.value)} /></Field>
              <Field label="Reranking"><select className="select" value={String(config.reranking.enabled)} onChange={(event) => set("reranking.enabled", event.target.value === "true")}><option value="true">enabled</option><option value="false">disabled</option></select></Field>
              {config.retrieval.strategy === "hybrid" && <><Field label="Vector weight"><input className="input" step="0.05" min={0} max={1} type="number" value={config.retrieval.vector_weight} onChange={(event) => set("retrieval.vector_weight", Number(event.target.value))} /></Field><Field label="BM25 weight"><input className="input" step="0.05" min={0} max={1} type="number" value={config.retrieval.bm25_weight} onChange={(event) => set("retrieval.bm25_weight", Number(event.target.value))} /></Field></>}
            </div>
            <Field label="Prompt template"><textarea className="textarea code" value={config.generation.prompt_template} onChange={(event) => set("generation.prompt_template", event.target.value)} /></Field>
            <div className="action-row"><button className="button" type="submit" disabled={!datasetId || !datasetReady || busy}><Play size={14} aria-hidden="true" />Run experiment</button><button className="button secondary" type="button" disabled={busy} onClick={() => void saveConfiguration()}><BookmarkPlus size={14} aria-hidden="true" />Save configuration</button></div>
          </form>
          {datasetId && !datasetReady && <div className="notice info-note" role="status">Add at least one document and one evaluation question to the selected dataset before starting a run.</div>}
          {saved.length > 0 && <label className="field saved-config"><span>Load saved configuration</span><select className="select" defaultValue="" onChange={(event) => loadConfiguration(event.target.value)}><option value="" disabled>Select configuration…</option>{saved.map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}</select></label>}
        </section>
        <section className="card section">
          <div className="section-head"><div><h2>Current run design</h2><p>The selected dataset is re-chunked and re-indexed under this exact configuration.</p></div><Beaker size={17} aria-hidden="true" /></div>
          <div className="code">chunk={config.chunking.size} overlap={config.chunking.overlap}{"\n"}retrieval={config.retrieval.strategy} top_k={config.retrieval.top_k}{"\n"}embedding={config.retrieval.strategy === "bm25" ? "not used (BM25)" : config.embedding.model}{"\n"}reranker={config.reranking.enabled ? config.reranking.model : "disabled"}{"\n"}generation={config.generation.model} temp={config.generation.temperature}</div>
          <div className="notice info-note">For interpretable experiments, change one variable at a time unless the goal is explicitly to measure interactions.</div>
        </section>
      </div>
      <section className="card section">
        <div className="section-head"><div><h2>Run history</h2><p>Open a run to inspect retrieval and generation traces question by question.</p></div></div>
        {runs.length ? <div className="table-wrap"><table><thead><tr><th>Name</th><th>Strategy</th><th>Chunk</th><th>Top K</th><th>Rerank</th><th>Hit rate</th><th>MRR</th><th>Latency</th><th>Status</th><th><span className="sr-only">Actions</span></th></tr></thead><tbody>{runs.map((run) => <tr key={run.id}><td><Link className="run-link" href={`/trace/${run.id}`}>{run.name}</Link></td><td>{run.config.retrieval.strategy}</td><td>{run.config.chunking.size}</td><td>{run.config.retrieval.top_k}</td><td>{run.config.reranking.enabled ? "yes" : "no"}</td><td>{fmt(run.aggregate_metrics?.hit_rate as number | null | undefined)}</td><td>{fmt(run.aggregate_metrics?.mrr as number | null | undefined)}</td><td>{ms(run.aggregate_metrics?.latency_ms as number | null | undefined)}</td><td><StatusBadge status={run.status} /></td><td>{!["running", "claimed"].includes(run.status) && <button className="icon-button" type="button" onClick={() => void deleteRun(run)} disabled={busy} aria-label={`Delete ${run.name}`}><Trash2 size={14} /></button>}</td></tr>)}</tbody></table></div> : <div className="empty">No runs yet. Create a dataset with documents and questions first.</div>}
      </section>
    </div>
  </>;
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="field"><span>{label}</span>{children}</label>;
}
