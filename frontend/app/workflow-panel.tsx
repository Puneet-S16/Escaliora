"use client";

import { useEffect, useState } from "react";
import { requestApi } from "../lib/api";
import { card, type Complaint, formatInstant, messageFrom, primary, secondary, statusLabel } from "../lib/complaints";

type Preview = { sender: string; recipient: string; subject: string; body: string; version: string; approved: boolean; retry: boolean };
const actions: Record<string, [string, string][]> = {
  draft: [["register", "Mark registered"]],
  registered: [["await_response", "Start awaiting response"]],
  responded: [["escalate", "Start company escalation"], ["resolve", "Mark resolved"]],
  overdue: [["escalate", "Start company escalation"], ["resolve", "Mark resolved"]],
  sent: [["resolve", "Mark resolved"], ["close", "Close complaint"]],
  handed_off: [["resolve", "Mark resolved"], ["close", "Close complaint"]],
  resolved: [["close", "Close complaint"]],
};
function post(data: object) {
  return { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) };
}

export function WorkflowPanel({ complaint, saved }: { complaint: Complaint; saved: (c: Complaint) => void }) {
  const [preview, setPreview] = useState<Preview | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const base = `/complaints/${complaint.id}`;
  async function work(fn: () => Promise<void>) {
    setBusy(true); setError("");
    try { await fn(); } catch (e) { setError(messageFrom(e)); } finally { setBusy(false); }
  }
  async function change(path: string, data: object) {
    saved(await requestApi<Complaint>(base + path, post(data)));
  }
  async function loadPreview() {
    setPreview(await requestApi<Preview>(base + "/deadline/mail-preview"));
  }
  return <section className={card}><h2 className="text-lg font-semibold">Next actions</h2>
    <fieldset disabled={busy} className="next-actions">
      {(actions[complaint.status] ?? []).map(([action, label]) =>
        <button key={action} className={["register","await_response","escalate"].includes(action) || complaint.status==="resolved" ? primary : secondary} onClick={() => void work(() => change("/actions", {action}))}>{label}</button>)}
      {["awaiting_response", "responded", "overdue"].includes(complaint.status) &&
        <form onSubmit={event => {
          event.preventDefault();
          const outcome = new FormData(event.currentTarget).get("outcome");
          void work(() => change("/responses", {outcome}));
        }}>
          <label>Company response outcome <select name="outcome" required defaultValue="">
            <option disabled value="">Choose outcome</option>
            {["partly_resolved", "rejected", "no_real_answer", "resolved"].map(o =>
              <option key={o} value={o}>{statusLabel(o)}</option>)}</select></label>
          <button className={complaint.status==="awaiting_response"?primary:secondary}>Record response</button>
        </form>}
      {complaint.deadline && ["draft","registered","awaiting_response","overdue"].includes(complaint.status) &&
        <button className={secondary} onClick={() => void work(loadPreview)}>Preview deadline email</button>}
      {preview && <div>
        <p>From {preview.sender}</p><p>To {preview.recipient}</p><p>{preview.subject}</p><p>{preview.body}</p>
        {preview.retry && <button className={secondary} onClick={() => void work(async () => {
          await requestApi(base + "/deadline/mail-approval", post({version:preview.version}));
          await loadPreview();
        })}>Retry this reminder email</button>}
        <button className={secondary} onClick={() => void work(async () => {
          await requestApi(base + "/deadline/mail-approval", preview.approved ? {method:"DELETE"} : post({version:preview.version}));
          await loadPreview();
        })}>{preview.approved ? "Revoke email approval" : "Approve this reminder email"}</button>
      </div>}
    </fieldset>{error && <p role="alert">{error}</p>}</section>;
}

type Notice = { id: string; complaint_id: string; title: string; created_at: string; read: boolean; mail_state: string };

export function Notifications({ open }: { open: (id: string) => void }) {
  const [items, setItems] = useState<Notice[] | null>(null);
  const [overdue,setOverdue]=useState<{id:string;title:string}[]>([]);
  const [page, setPage] = useState(0);
  const [refresh, setRefresh] = useState(0);
  const [error, setError] = useState("");
  useEffect(() => {
    const abort = new AbortController();
    async function load() {
      try {
        const rows = await requestApi<Notice[]>(`/notifications?limit=20&offset=${page * 20}`, {signal:abort.signal});
        const current: {id:string;title:string}[]=[];
        for(let offset=0;;offset+=100){
          const cases=await requestApi<{id:string;status:string;title:string}[]>("/complaints?limit=100&offset="+offset,{signal:abort.signal});
          current.push(...cases.filter(c=>c.status==="overdue"));
          if(cases.length<100) break;
        }
        if (!abort.signal.aborted) { setOverdue(current);setItems(rows); setError(""); }
      } catch (e) { if (!abort.signal.aborted) setError(messageFrom(e)); }
    }
    void load();
    const interval = setInterval(() => void load(), 15000);
    return () => { clearInterval(interval); abort.abort(); };
  }, [page, refresh]);
  return <section className={card}><h2 className="text-lg font-semibold">Needs attention</h2>
    {items && !error && (!overdue.length ? <p className="muted">No complaints currently overdue.</p> : overdue.map(c=><button className="attention-row" key={c.id} onClick={()=>open(c.id)}><strong>{c.title}</strong><small>Overdue · Review next action</small></button>))}
    {!items && !error && <p role="status">Checking deadlines…</p>}
    <details className="notice-history"><summary>Reminder history</summary>

    {items?.length === 0 && !error && <p className="muted">No reminders on this page.</p>}
    {items?.map(n => <div key={n.id} className="mt-3">
      <button className={secondary} onClick={() => open(n.complaint_id)}>{n.title}</button>
      <p>Reminder recorded · {formatInstant(n.created_at)} IST · Email {statusLabel(n.mail_state)}</p>
      {n.mail_state === "failed" && <p>Delivery failed. Check the current complaint before retrying.</p>}
      {n.mail_state === "delivery_unknown" && <p>Check Mailpit for this reminder before retrying. Message ID: {n.id}@escaliora.invalid</p>}
      {!n.read && <button className={secondary} onClick={async () => {
        try { await requestApi("/notifications/" + n.id, {method:"PATCH"}); setRefresh(x => x + 1); }
        catch (e) { setError(messageFrom(e)); }
      }}>Mark read</button>}
    </div>)}
    {page > 0 && <button className={secondary} onClick={() => setPage(p => p-1)}>Previous reminders</button>}
    {items?.length === 20 && <button className={secondary} onClick={() => setPage(p => p+1)}>More reminders</button>}
    </details>{error && <p role="alert">{error}</p>}
  </section>;
}
