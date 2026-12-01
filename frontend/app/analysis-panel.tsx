"use client";

import { useEffect, useState } from "react";
import { apiUrl, requestApi } from "../lib/api";
import { card, type Complaint, messageFrom, primary, secondary, statusLabel } from "../lib/complaints";

type SavedFact = { uncertain: boolean; evidence_id: string; id: string; field: string; value: string; filename: string; page: number; quote: string; confidence: number };
type Preview = { sources: Record<string, {filename: string}>; id: string; destination: string; version: string; request: object };
type Fact = { value: string; source: string; quote: string; confidence: number };
type Result = {
  analysis: { category: string; summaries: Record<string, string>; fields: Record<string, Fact | null>; missing_evidence: string[] };
  uncertain: string[];
  fact_ids: Record<string, string>;
  sources: Record<string, { filename: string; page: number }>;
};


export function AnalysisPanel({ caseId, onSaved }: { caseId: string; onSaved: (item: Complaint) => void }) {
  const [preview, setPreview] = useState<Preview | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [facts, setFacts] = useState<SavedFact[]>([]);
  const [revision, setRevision] = useState(0);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const base = "/complaints/" + caseId;

  async function work(action: () => Promise<void>) {
    setError("");
    setPending(true);
    try { await action(); } catch (failure) { setError(messageFrom(failure)); }
    finally { setPending(false); }
  }

  useEffect(() => {
    const controller = new AbortController();
    requestApi<SavedFact[]>(base + "/analysis/facts", { signal: controller.signal }).then(
      (items) => { if (!controller.signal.aborted) setFacts(items); },
      (failure: unknown) => { if (!controller.signal.aborted) setError(messageFrom(failure)); },
    );
    return () => controller.abort();
  }, [base, revision]);

  async function review(id: string, decision: "confirm" | "reject", value?: string) {
    const saved = await requestApi<Complaint>(base + "/analysis/facts/" + id, {
      method: "PATCH", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision, value }),
    });
    onSaved(saved);
    setRevision((old) => old + 1);
  }
  return <section className={card}>
    <h2 className="text-lg font-semibold">Analyse evidence</h2>
    <button className={secondary} disabled={pending} onClick={() => void work(async () => {
      setResult(null); setPreview(null);
      setPreview(await requestApi<Preview>(base + "/analysis/preview", { method: "POST" }));
    })}>Prepare masked request</button>
    {preview && <div className="mt-4 space-y-3">
      <p>Review the exact request to {preview.destination}. Approving sends this text to the model.</p>
      <ul>{Object.entries(preview.sources).map(([page, file]) => <li key={page}>{page} · {file.filename}</li>)}</ul>
      <pre className="max-h-72 overflow-auto whitespace-pre-wrap break-words">{JSON.stringify(preview.request, null, 2)}</pre>
      <button className={primary} disabled={pending} onClick={() => void work(async () => {
        setResult(await requestApi<Result>(base + "/analysis/run", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ request_id: preview.id, approved_version: preview.version }) }));
        setRevision((old) => old + 1); setPreview(null);
      })}>Approve and analyse</button>
      <button className={secondary} disabled={pending} onClick={() => void work(async () => { await requestApi(base + "/analysis/" + preview.id, { method: "DELETE" }); setPreview(null); })}>Cancel</button>
    </div>}
    {result && <div className="mt-4 space-y-3">
      <h3 className="font-semibold">{statusLabel(result.analysis.category)}</h3>
      {Object.entries(result.analysis.summaries).map(([key, summary]) => <p key={key}>{result.sources[key].filename}, page {result.sources[key].page} — {summary}</p>)}
      {result.analysis.missing_evidence.length > 0 && <><h3>Missing evidence</h3><ul>{result.analysis.missing_evidence.map((item, i) => <li key={i}>{item}</li>)}</ul></>}
      {Object.entries(result.analysis.fields).filter(([name, fact]) => !fact && !result.uncertain.includes(name)).map(([name]) => <p key={name}>{statusLabel(name)} — missing or conflicting</p>)}
    </div>}
    {facts.map((fact) => <form key={fact.id} className="space-y-2 border-t py-3" onSubmit={(event) => {
      event.preventDefault();
      const value = String(new FormData(event.currentTarget).get("value")).trim();
      void work(() => review(fact.id, "confirm", value));
    }}>
      <p>{fact.filename}, page {fact.page} · {Math.round(fact.confidence * 100)}% model confidence</p>
      <blockquote>{fact.quote}</blockquote>
      {fact.uncertain && <p>OCR could not reliably read this identifier. Check the original for spacing and the letter O versus zero.{" "}
        <a className="underline" href={apiUrl(`/evidence/${fact.evidence_id}/preview?page=${fact.page}`)} target="_blank" rel="noreferrer">Open source page</a>
      </p>}
      <label>{statusLabel(fact.field)} <input className="border p-2" name="value" defaultValue={fact.uncertain ? "" : fact.value} required /></label>
      <button className={primary} disabled={pending}>Confirm value</button>
      <button type="button" className={secondary} disabled={pending} onClick={() => void work(() => review(fact.id, "reject"))}>Reject</button>
    </form>)}
    {pending && <p role="status">Processing…</p>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
