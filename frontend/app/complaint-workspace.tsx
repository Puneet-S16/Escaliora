"use client";

import { useEffect, useState } from "react";
import { requestApi } from "../lib/api";
import { card, type Complaint, formatInstant, messageFrom, PAGE_SIZE, primary, secondary, statusLabel,
  type Summary } from "../lib/complaints";

import { activeReply, nextActions } from "../lib/progress";
import { LiveTimeline } from "./live-timeline";
import { ComplaintForm } from "./complaint-form";
import { EvidencePanel } from "./evidence-panel";
import { PackagePanel } from "./package-panel";
import { NchPanel } from "./nch-panel";
import { CompanyEmail } from "./company-email";
import { DraftPanel } from "./draft-panel";
import { Notifications, WorkflowPanel } from "./workflow-panel";

const sections = ["Overview", "Evidence", "Escalation draft", "Case packages"] as const;
type Section = typeof sections[number];

function Status({ value }: { value: string }) {
  return <span className="status-pill" data-state={value}>{statusLabel(value)}</span>;
}

// The list endpoint returns summaries. Read the deadline from the existing owner-scoped detail endpoint.
function ComplaintRow({ item, open }: { item: Summary; open: (section?:Section) => void }) {
  const [detail, setDetail] = useState<Complaint | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, retry] = useState(0);
  useEffect(() => {
    const abort = new AbortController();
    requestApi<Complaint>("/complaints/"+item.id, {signal:abort.signal})
      .then(value => { if (!abort.signal.aborted) setDetail(value); })
      .catch(() => { if (!abort.signal.aborted) setFailed(true); });
    return () => abort.abort();
  }, [item.id, attempt]);
  const value = detail ?? item;
  return <li className="case-row">
    <div><button className="case-name" onClick={()=>open()}>{value.title}</button>
      {detail && <p className="muted">{detail.provider?.name || "Company not entered"}</p>}
      <button className="row-action" onClick={()=>open(["sent","handed_off"].includes(value.status)?"Case packages":["approved","escalation_drafting"].includes(value.status)?"Escalation draft":"Overview")}>{["sent","handed_off"].includes(value.status)?"Open case packages":["approved","escalation_drafting"].includes(value.status)?"Open escalation draft":"Open complaint"}</button></div>
    <div><Status value={value.status}/></div>
    <div className="deadline"><small>Response deadline</small>
      {failed ? <button className="text-link" onClick={()=>{setFailed(false); retry(n=>n+1);}}>Retry deadline</button>
        : detail ? !activeReply(detail.status) ? "No active deadline" : detail.deadline ? <time dateTime={detail.deadline.due_at}>{formatInstant(detail.deadline.due_at)} IST</time> : "No deadline set" : "Loading…"}
    </div>
  </li>;
}

function ComplaintList({ onSelect,create }: { create:()=>void; onSelect: (id: string,section?:Section) => void }) {
  const [items, setItems] = useState<Summary[] | null>(null);
  const [more, setMore] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    requestApi<Summary[]>(`/complaints?limit=${PAGE_SIZE}`, { signal: controller.signal }).then(
      (cases) => {
        if (controller.signal.aborted) return;
        setItems(cases);
        setMore(cases.length === PAGE_SIZE);
      },
      (failure: unknown) => { if (!controller.signal.aborted) setError(messageFrom(failure)); },
    );
    return () => controller.abort();
  }, [attempt]);

  async function append() {
    if (pending || !items) return;
    setPending(true);
    setError("");
    try {
      const cases = await requestApi<Summary[]>(`/complaints?limit=${PAGE_SIZE}&offset=${items.length}`);
      setItems([...items, ...cases]);
      setMore(cases.length === PAGE_SIZE);
    } catch (failure) {
      setError(messageFrom(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <section className={card} aria-label="Your complaints">
      <h2>Complaint register {items && <span className="count">{items.length}{more?"+":""}</span>}</h2>
      {!items && !error && <p role="status">Loading complaints…</p>}
      {items?.length === 0 && <p className="text-[var(--subtle)]">Create a complaint to start tracking it.</p>}{items?.length===0 && <button className={secondary} onClick={create}>New complaint</button>}
      {items?.length === 1 && <p className="muted">Open your complaint to see its timeline and next action.</p>}
      {items && (
        <ul className="case-list">
          {items.map(item => <ComplaintRow key={item.id} item={item} open={section=>onSelect(item.id,section)}/>)}
        </ul>
      )}
      {error && <p role="alert" className="mt-3 text-red-800">{error}</p>}
      {!items && error && <button className={secondary} onClick={() => { setError(""); setAttempt((value) => value + 1); }}>Retry complaints</button>}
      {more && <button className={`${secondary} mt-5`} disabled={pending} onClick={() => void append()}>Load more complaints</button>}
    </section>
  );
}

function ComplaintDetail({ caseId, initial, onDeleted }: { caseId: string; initial:Section; onDeleted: () => void }) {
  const [complaint, setComplaint] = useState<Complaint | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [section, setSection] = useState<Section>(initial);
  const [visited,setVisited] = useState<Partial<Record<Section,boolean>>>({[initial]:true});
  function navigate(name: Section) {
    setVisited(previous => ({...previous,[name]:true}));
    setSection(name);
  }
  const [editing, setEditing] = useState(false);
  const [pending, setPending] = useState(false);
  const [timelineRevision, setTimelineRevision] = useState(0);
  const [error, setError] = useState("");
  const path = `/complaints/${caseId}`;

  useEffect(() => {
    const controller = new AbortController();
    requestApi<Complaint>(path, { signal: controller.signal }).then(
      (value) => { if (!controller.signal.aborted) setComplaint(value); },
      (failure: unknown) => { if (!controller.signal.aborted) setError(messageFrom(failure)); },
    );
    return () => controller.abort();
  }, [path, attempt]);

  const status = complaint?.status;
  useEffect(() => {
    if (status !== "awaiting_response" || editing) return;
    const controller = new AbortController();
    const timer = window.setInterval(async () => {
      if (document.visibilityState !== "visible") return;
      try {
        const value = await requestApi<Complaint>(path, {signal:controller.signal});
        if (!controller.signal.aborted && value.status !== "awaiting_response") {
          setComplaint(current => current?.status === "awaiting_response" ? value : current);
          setTimelineRevision(revision => revision + 1);
        }
      } catch {
        // A later poll retries when the connection returns.
      }
    }, 10000);
    return () => {controller.abort(); window.clearInterval(timer);};
  }, [path,status,editing]);

  async function remove() {
    if (pending || !window.confirm("Delete this complaint and its evidence?")) return;
    setPending(true);
    setError("");
    try {
      await requestApi<void>(path, { method: "DELETE" });
      onDeleted();
    } catch (failure) {
      setError(messageFrom(failure));
    } finally {
      setPending(false);
    }
  }

  if (!complaint) {
    return error
      ? <section className={card}><p role="alert" className="mb-3 text-red-800">{error}</p>
          <button className={secondary} onClick={() => { setError(""); setAttempt((value) => value + 1); }}>Retry complaint</button>
        </section>
      : <p role="status">Loading complaint…</p>;
  }

  const details = [
    ["Company", complaint.provider?.name],
    ["Original complaint date", complaint.complaint_date],
    ["Company complaint reference", complaint.company_reference],
    ["Product or service", complaint.transaction?.product_name],
    ["Purchase date", complaint.transaction?.purchase_date],
    ["Amount paid (INR)", complaint.transaction?.amount_paid],
    ["Order or transaction reference", complaint.transaction?.reference],
    ["Seller-registered email or mobile", complaint.transaction?.seller_contact],
    ["Purchase state", complaint.purchase_state],
    ["Purchase district", complaint.purchase_district],
  ];
  const refreshTimeline = () => setTimelineRevision((revision) => revision + 1);

  const canDraft = ["escalation_drafting","approved"].includes(complaint.status);
  const canPackage = ["sent","handed_off"].includes(complaint.status);
  const nextSection = canDraft ? "Escalation draft" : canPackage ? "Case packages" : "Overview";
  function saved(value: Complaint) {
    setComplaint(value);
    refreshTimeline();
    if (value.status === "escalation_drafting" && value.status !== status) navigate("Escalation draft");
    if (value.status === "sent" && value.status !== status) navigate("Case packages");
  }
  return (
    <div className="detail-layout">
      <header className="detail-head"><div><Status value={complaint.status}/><h1>{complaint.title}</h1>
        <p className="muted">{complaint.provider?.name}</p></div>
      </header>
      <section className="case-brief" aria-label="What happened and next action">
        <div><h2>{statusLabel(complaint.status)}</h2><p>{nextActions[complaint.status]?.[0]}</p></div>
        {nextSection!=="Overview" ? <button className={primary} onClick={()=>{
          navigate(nextSection);
          requestAnimationFrame(()=>document.querySelector<HTMLElement>(".section-content:not([hidden])")?.focus());
        }}>{nextActions[complaint.status][1]}</button>
        : complaint.status==="closed" ? <a href="#activity-history" onClick={()=>navigate("Overview")}>Activity history</a> :
        <WorkflowPanel key={complaint.updated_at} complaint={complaint} saved={saved}/>}
      </section>
      <LiveTimeline complaint={complaint} revision={timelineRevision}/>
      <nav className="section-nav" aria-label="Complaint sections">{sections.map(name =>
        <button key={name} aria-current={section===name?"page":undefined} onClick={()=>navigate(name)}>{name}</button>
      )}</nav>
      {section === "Overview" && <>
        {canPackage && <WorkflowPanel key={complaint.updated_at} complaint={complaint} saved={saved}/>}
      {editing ? (
        <ComplaintForm complaint={complaint} onCancel={() => setEditing(false)} onSaved={(saved) => {
          setComplaint(saved);
          setEditing(false);
          refreshTimeline();
        }} />
      ) : (
        <section className={card}>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <h2 className="min-w-0 break-words text-2xl font-semibold">Complaint details</h2>
            <div className="flex flex-wrap gap-2">
              <button className={secondary} disabled={pending} onClick={() => setEditing(true)}>Edit complaint</button>
              <button className={`${secondary} text-red-800`} disabled={pending} onClick={() => void remove()}>Delete complaint</button>
            </div>
          </div>
          {complaint.description && <p className="mt-4 whitespace-pre-wrap break-words">{complaint.description}</p>}
          <dl className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {details.map(([label, value]) => (
              <div key={label}>
                <dt className="text-sm text-[var(--subtle)]">{label}</dt>
                <dd className="break-words font-medium">{value ?? "Missing"}</dd>
              </div>
            ))}
          </dl>
          {error && <p role="alert" className="mt-4 text-red-800">{error}</p>}
        </section>
      )}
      </>}
      {visited.Evidence && <div hidden={section!=="Evidence"}><EvidencePanel caseId={caseId} onChanged={refreshTimeline} /></div>}
      {visited["Escalation draft"] && <div className="section-content" tabIndex={-1} hidden={section!=="Escalation draft"}>
        {complaint.status === "approved" && <CompanyEmail complaint={complaint} saved={saved}/>}
        <DraftPanel key={complaint.updated_at} complaint={complaint} saved={saved} readOnly={!canDraft}/>
      </div>}
      {visited["Case packages"] && <div className="section-content" tabIndex={-1} hidden={section!=="Case packages"}>{canPackage ? <>
        <PackagePanel id={complaint.id} onChange={async()=>saved(await requestApi<Complaint>(path))}/>
        <NchPanel id={complaint.id}/>
      </> : <section className={card}><h2>Case packages</h2><p className="muted">Packages are available after the approved company email is sent.</p></section>}</div>}
    </div>
  );
}

export function ComplaintWorkspace() {
  const [view, setView] = useState<{ kind: "list" | "create" } | { kind: "detail"; id: string; initial:Section }>({ kind: "list" });
  const back = () => setView({ kind: "list" });
  const open = (id: string,initial:Section="Overview") => setView({ kind: "detail", id,initial });
  return (
    <div className="workspace-body">
      {view.kind === "list" ? <header className="page-head"><div>
        <h1>Your complaints</h1></div><button onClick={() => setView({kind:"create"})} className={primary}>New complaint</button></header>
        : <button onClick={back} className="back-link">Back to complaints</button>}
      {view.kind === "list" && <div className="dashboard-grid"><ComplaintList onSelect={open} create={()=>setView({kind:"create"})}/><Notifications open={open}/></div>}
      {view.kind === "create" && <ComplaintForm onSaved={(saved) => open(saved.id)} onCancel={back} />}
      {view.kind === "detail" && <ComplaintDetail key={view.id} caseId={view.id} initial={view.initial} onDeleted={back} />}
    </div>
  );
}
