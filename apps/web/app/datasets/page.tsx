"use client";

import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Database, Download, FilePlus2, LockKeyhole, Plus, Trash2, Upload } from "lucide-react";

import { API, api } from "@/lib";
import type { Dataset, DatasetDetail, DocumentRecord } from "@/types";
import { Topbar } from "@/components/Topbar";

export default function Datasets() {
  const [items, setItems] = useState<Dataset[]>([]);
  const [selected, setSelected] = useState("");
  const [detail, setDetail] = useState<DatasetDetail | null>(null);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const data = await api<Dataset[]>("/datasets");
      setItems(data);
      setSelected((current) => current && data.some((item) => item.id === current) ? current : data[0]?.id ?? "");
      setError("");
    } catch (reason) {
      setError((reason as Error).message);
    }
  }, []);

  const loadDetail = useCallback(async (datasetId: string) => {
    if (!datasetId) { setDetail(null); return; }
    setDetail(null);
    try {
      setDetail(await api<DatasetDetail>(`/datasets/${datasetId}`));
      setError("");
    } catch (reason) {
      setError((reason as Error).message);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => { void loadDetail(selected); }, [selected, loadDetail]);

  async function refresh() {
    await load();
    if (selected) await loadDetail(selected);
  }

  async function create(event: FormEvent) {
    event.preventDefault();
    setBusy(true); setMessage(""); setError("");
    try {
      const created = await api<Dataset>("/datasets", { method: "POST", body: JSON.stringify({ name, description }) });
      setName(""); setDescription(""); setSelected(created.id); setMessage("Dataset created.");
      await load(); await loadDetail(created.id);
    } catch (reason) { setError((reason as Error).message); }
    finally { setBusy(false); }
  }

  async function upload(files: FileList | null) {
    if (!files || !selected || detail?.locked) return;
    setBusy(true); setMessage(""); setError("");
    try {
      const form = new FormData();
      Array.from(files).forEach((file) => form.append("files", file));
      await api(`/datasets/${selected}/documents`, { method: "POST", body: form });
      setMessage(`${files.length} document(s) added.`); await refresh();
    } catch (reason) { setError((reason as Error).message); }
    finally { setBusy(false); }
  }

  async function importQuestions(file: File | undefined) {
    if (!file || !selected || detail?.locked) return;
    setBusy(true); setMessage(""); setError("");
    try {
      const form = new FormData(); form.append("file", file);
      const payload = await api<{ imported: number }>(`/datasets/${selected}/questions/import-file`, { method: "POST", body: form });
      setMessage(`${payload.imported} question(s) imported.`); await refresh();
    } catch (reason) { setError((reason as Error).message); }
    finally { setBusy(false); }
  }

  async function removeDocument(documentId: string) {
    if (!selected || detail?.locked) return;
    setBusy(true); setError("");
    try { await api(`/datasets/${selected}/documents/${documentId}`, { method: "DELETE" }); setMessage("Document removed."); await refresh(); }
    catch (reason) { setError((reason as Error).message); }
    finally { setBusy(false); }
  }

  async function removeQuestion(questionId: string) {
    if (!selected || detail?.locked) return;
    setBusy(true); setError("");
    try { await api(`/datasets/${selected}/questions/${questionId}`, { method: "DELETE" }); setMessage("Question removed."); await refresh(); }
    catch (reason) { setError((reason as Error).message); }
    finally { setBusy(false); }
  }

  return <>
    <Topbar title="Datasets" subtitle="Curate source documents, evaluation questions, references, and relevance labels." />
    <div className="page">
      {message && <div className="notice success" role="status">{message}</div>}
      {error && <div className="notice error" role="alert">{error}</div>}
      {detail?.locked && <div className="notice lock-notice"><LockKeyhole size={15} aria-hidden="true" /><span>This dataset is locked because experiment runs reference it. Delete those runs or create a new dataset before changing documents or questions.</span></div>}

      <div className="grid two">
        <section className="card section">
          <div className="section-head"><div><h2>Evaluation datasets</h2><p>Documents and question sets stay reusable across experiments.</p></div><Database size={17} aria-hidden="true" /></div>
          <div className="grid three">
            {items.map((dataset) => <button type="button" key={dataset.id} onClick={() => setSelected(dataset.id)} className={`card dataset-card ${selected === dataset.id ? "selected" : ""}`}>
              <div className="dataset-title"><h3>{dataset.name}</h3>{dataset.locked && <LockKeyhole size={13} aria-label="Locked dataset" />}</div>
              <p>{dataset.description || "No description"}</p>
              <div className="meta-row"><span>{dataset.document_count} docs</span><span>{dataset.question_count} questions</span></div>
            </button>)}
          </div>
          {!items.length && <div className="empty">Create the first dataset to begin.</div>}
        </section>
        <section className="card section">
          <div className="section-head"><div><h2>Create dataset</h2><p>Use stable datasets to make experiment comparisons meaningful.</p></div><Plus size={17} aria-hidden="true" /></div>
          <form className="grid" onSubmit={create}>
            <label className="field"><span>Name</span><input className="input" value={name} onChange={(event) => setName(event.target.value)} maxLength={140} required /></label>
            <label className="field"><span>Description</span><textarea className="textarea" value={description} onChange={(event) => setDescription(event.target.value)} maxLength={2000} /></label>
            <button className="button" type="submit" disabled={busy}>Create dataset</button>
          </form>
        </section>
      </div>

      <div className="grid two">
        <section className="card section">
          <div className="section-head"><div><h2>Source documents</h2><p>PDF, DOCX, TXT, and Markdown. UTF-8 text only.</p></div><Upload size={17} aria-hidden="true" /></div>
          <input className="input" type="file" multiple disabled={!selected || detail?.locked || busy} accept=".pdf,.docx,.txt,.md" onChange={(event) => void upload(event.target.files)} aria-label="Upload source documents" />
          <div className="stack-gap">
            {detail?.documents.map((doc) => <div className="chunk row-between" key={doc.id}><div><strong>{doc.filename}</strong><span className="muted block">{Math.max(1, Math.round(doc.size_bytes / 1024))} KB</span></div>{!detail.locked && <button className="icon-button" type="button" onClick={() => void removeDocument(doc.id)} disabled={busy} aria-label={`Delete ${doc.filename}`}><Trash2 size={15} /></button>}</div>)}
            {selected && !detail?.documents.length && <div className="empty">No documents in this dataset yet.</div>}
          </div>
        </section>
        <QuestionForm datasetId={selected} documents={detail?.documents ?? []} locked={Boolean(detail?.locked)} busy={busy} onSaved={async () => { setMessage("Question added."); await refresh(); }} onError={setError} />
      </div>

      <section className="card section">
        <div className="section-head"><div><h2>Evaluation questions</h2><p>References and relevance labels make retrieval and answer metrics measurable.</p></div><FilePlus2 size={17} aria-hidden="true" /></div>
        {detail?.questions.length ? <div className="question-list">{detail.questions.map((question) => <article className="chunk" key={question.id}><div className="row-between"><strong>{question.text}</strong>{!detail.locked && <button className="icon-button" type="button" onClick={() => void removeQuestion(question.id)} disabled={busy} aria-label="Delete evaluation question"><Trash2 size={15} /></button>}</div><p>{question.reference_answer || "No reference answer."}</p><span className="muted">{question.relevant_document_ids.length ? `${question.relevant_document_ids.length} relevant document label(s)` : "No relevance labels"}</span></article>)}</div> : <div className="empty">No evaluation questions yet.</div>}
      </section>

      <section className="card section">
        <div className="section-head"><div><h2>Question set import / export</h2><p>Move evaluation sets between RAGBench and external labeling workflows.</p></div><Download size={17} aria-hidden="true" /></div>
        <div className="action-row">
          <label className={`button secondary ${detail?.locked ? "disabled" : ""}`}>Import JSON / CSV<input hidden type="file" accept=".json,.csv" disabled={!selected || detail?.locked || busy} onChange={(event) => void importQuestions(event.target.files?.[0])} /></label>
          {selected && <><a className="button secondary" href={`${API}/datasets/${selected}/questions/export?format=json`}>Export JSON</a><a className="button secondary" href={`${API}/datasets/${selected}/questions/export?format=csv`}>Export CSV</a></>}
        </div>
      </section>
    </div>
  </>;
}

function QuestionForm({ datasetId, documents, locked, busy, onSaved, onError }: { datasetId: string; documents: DocumentRecord[]; locked: boolean; busy: boolean; onSaved: () => Promise<void>; onError: (message: string) => void }) {
  const [text, setText] = useState("");
  const [reference, setReference] = useState("");
  const [relevant, setRelevant] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    setText("");
    setReference("");
    setRelevant([]);
  }, [datasetId]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!datasetId || locked) return;
    setSubmitting(true);
    onError("");
    try {
      await api(`/datasets/${datasetId}/questions`, { method: "POST", body: JSON.stringify({ text, reference_answer: reference || null, relevant_document_ids: relevant }) });
      setText(""); setReference(""); setRelevant([]); await onSaved();
    } catch (reason) { onError((reason as Error).message); }
    finally { setSubmitting(false); }
  }

  const toggle = (id: string) => setRelevant((current) => current.includes(id) ? current.filter((value) => value !== id) : [...current, id]);

  return <section className="card section">
    <div className="section-head"><div><h2>Add evaluation question</h2><p>Attach reference answers and relevant documents when labels exist.</p></div><FilePlus2 size={17} aria-hidden="true" /></div>
    <form className="grid" onSubmit={submit}>
      <label className="field"><span>Question</span><textarea className="textarea" value={text} onChange={(event) => setText(event.target.value)} maxLength={4000} disabled={locked} required /></label>
      <label className="field"><span>Reference answer (optional)</span><textarea className="textarea" value={reference} onChange={(event) => setReference(event.target.value)} maxLength={12000} disabled={locked} /></label>
      <fieldset className="field fieldset" disabled={locked}><legend>Relevant documents (optional labels)</legend><div className="code">{documents.length ? documents.map((doc) => <label key={doc.id} className="check-row"><input type="checkbox" checked={relevant.includes(doc.id)} onChange={() => toggle(doc.id)} />{doc.filename}</label>) : "Upload documents before assigning relevance labels."}</div></fieldset>
      <button type="submit" disabled={!datasetId || locked || busy || submitting} className="button">{submitting ? "Adding…" : "Add question"}</button>
    </form>
  </section>;
}
