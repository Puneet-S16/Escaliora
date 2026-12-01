"use client";

import Link from "next/link";
import { useEffect, useMemo, useState, useSyncExternalStore, type FormEvent } from "react";
import { requestApi } from "../lib/api";
import {
  card,
  type Complaint,
  formatInstant,
  messageFrom,
  PAGE_SIZE,
  primary,
  secondary,
  statusLabel,
  type Summary,
} from "../lib/complaints";

import { activeReply, nextActions } from "../lib/progress";
import { LiveTimeline } from "./live-timeline";
import { ComplaintForm } from "./complaint-form";
import { EvidencePanel } from "./evidence-panel";
import { PackagePanel } from "./package-panel";
import { NchPanel } from "./nch-panel";
import { CompanyEmail } from "./company-email";
import { DraftPanel } from "./draft-panel";
import { Notifications, WorkflowPanel } from "./workflow-panel";

type AccountInfo = { id: string; email: string };
type FilterTab = "all" | "active" | "escalated" | "resolved";

const sections = ["Overview", "Evidence", "Escalation draft", "Case packages"] as const;
type Section = (typeof sections)[number];

const checklistItems = [
  { id: "receipt", label: "Order invoice, payment confirmation, or bank statement" },
  { id: "reference", label: "Company complaint ticket number or support reference" },
  { id: "proof", label: "Screenshots of emails, chats, or defective/undelivered item" },
  { id: "outcome", label: "Clear requested resolution (refund, replacement, or repair)" },
];

const escalationStages = [
  { num: "01", title: "Record case", text: "Log company details, order reference, and the outcome you want." },
  { num: "02", title: "Attach proof", text: "Upload receipts, emails, or photos and verify extracted facts." },
  { num: "03", title: "Track deadline", text: "Mark registered and monitor the company reply window in IST." },
  { num: "04", title: "Escalate & hand off", text: "Approve a cited draft, preview the email, or export a filing kit." },
];

function deriveNameFromEmail(email?: string): string {
  if (!email) return "there";
  const local = email.split("@")[0] ?? "";
  const cleaned = local
    .replace(/[._-]+/g, " ")
    .replace(/\d+/g, " ")
    .trim();
  const words = cleaned
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1).toLowerCase());
  if (words.length > 0) return words.join(" ");
  const fallback = local.slice(0, 18);
  return fallback ? fallback.charAt(0).toUpperCase() + fallback.slice(1) : "there";
}

function getTimeGreeting(): { label: string; today: string } {
  const now = new Date();
  const hour = Number(
    new Intl.DateTimeFormat("en-IN", { timeZone: "Asia/Kolkata", hour: "numeric", hourCycle: "h23" }).format(now),
  );
  const label = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  const today = new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    weekday: "long",
    day: "numeric",
    month: "long",
  }).format(now);
  return { label, today };
}

function Status({ value }: { value: string }) {
  return (
    <span className="status-pill" data-state={value}>
      {statusLabel(value)}
    </span>
  );
}

// The list endpoint returns summaries. Read the deadline from the existing owner-scoped detail endpoint.
function ComplaintRow({ item, open }: { item: Summary; open: (section?: Section) => void }) {
  const [detail, setDetail] = useState<Complaint | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, retry] = useState(0);
  useEffect(() => {
    const abort = new AbortController();
    requestApi<Complaint>("/complaints/" + item.id, { signal: abort.signal })
      .then((value) => {
        if (!abort.signal.aborted) setDetail(value);
      })
      .catch(() => {
        if (!abort.signal.aborted) setFailed(true);
      });
    return () => abort.abort();
  }, [item.id, attempt]);
  const value = detail ?? item;
  const targetSection: Section = ["sent", "handed_off"].includes(value.status)
    ? "Case packages"
    : ["approved", "escalation_drafting"].includes(value.status)
      ? "Escalation draft"
      : "Overview";
  const actionLabel = ["sent", "handed_off"].includes(value.status)
    ? "Open case packages"
    : ["approved", "escalation_drafting"].includes(value.status)
      ? "Open escalation draft"
      : "Open complaint";

  return (
    <li className="case-row">
      <div className="case-row-main">
        <button className="case-name" onClick={() => open()}>
          {value.title}
        </button>
        {detail && <p className="muted case-company">{detail.provider?.name || "Company not entered"}</p>}
        <button className="row-action" onClick={() => open(targetSection)}>
          {actionLabel}
        </button>
      </div>
      <div className="case-row-status">
        <Status value={value.status} />
      </div>
      <div className="deadline">
        <small>Response deadline</small>
        {failed ? (
          <button
            className="text-link"
            onClick={() => {
              setFailed(false);
              retry((n) => n + 1);
            }}
          >
            Retry deadline
          </button>
        ) : detail ? (
          !activeReply(detail.status) ? (
            "No active deadline"
          ) : detail.deadline ? (
            <time dateTime={detail.deadline.due_at}>{formatInstant(detail.deadline.due_at)} IST</time>
          ) : (
            "No deadline set"
          )
        ) : (
          "Loading…"
        )}
      </div>
    </li>
  );
}

function ComplaintList({
  onSelect,
  create,
  onLoaded,
}: {
  create: () => void;
  onSelect: (id: string, section?: Section) => void;
  onLoaded?: (cases: Summary[]) => void;
}) {
  const [items, setItems] = useState<Summary[] | null>(null);
  const [more, setMore] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState<FilterTab>("all");

  useEffect(() => {
    const controller = new AbortController();
    requestApi<Summary[]>(`/complaints?limit=${PAGE_SIZE}`, { signal: controller.signal }).then(
      (cases) => {
        if (controller.signal.aborted) return;
        setItems(cases);
        setMore(cases.length === PAGE_SIZE);
        onLoaded?.(cases);
      },
      (failure: unknown) => {
        if (!controller.signal.aborted) setError(messageFrom(failure));
      },
    );
    return () => controller.abort();
  }, [attempt, onLoaded]);

  async function append() {
    if (pending || !items) return;
    setPending(true);
    setError("");
    try {
      const cases = await requestApi<Summary[]>(`/complaints?limit=${PAGE_SIZE}&offset=${items.length}`);
      const merged = [...items, ...cases];
      setItems(merged);
      setMore(cases.length === PAGE_SIZE);
      onLoaded?.(merged);
    } catch (failure) {
      setError(messageFrom(failure));
    } finally {
      setPending(false);
    }
  }

  const filteredItems = useMemo(() => {
    if (!items) return null;
    if (filter === "all") return items;
    if (filter === "active") {
      return items.filter((c) => ["draft", "registered", "awaiting_response", "overdue", "responded"].includes(c.status));
    }
    if (filter === "escalated") {
      return items.filter((c) => ["escalation_drafting", "approved", "sent", "handed_off"].includes(c.status));
    }
    return items.filter((c) => ["resolved", "closed"].includes(c.status));
  }, [items, filter]);

  return (
    <section className={card} aria-label="Your complaints">
      <div className="register-head">
        <div>
          <h2>
            Complaint register{" "}
            {items && (
              <span className="count">
                {items.length}
                {more ? "+" : ""}
              </span>
            )}
          </h2>
          {items && items.length === 1 && (
            <p className="muted register-sub">Open your complaint to see its timeline and next action.</p>
          )}
          {items && items.length > 1 && (
            <p className="muted register-sub">Select any complaint to inspect evidence, deadlines, or escalation packages.</p>
          )}
        </div>
        {items && items.length > 0 && (
          <div className="register-filters" role="group" aria-label="Filter complaints by stage">
            {(
              [
                ["all", "All"],
                ["active", "Active"],
                ["escalated", "Escalated"],
                ["resolved", "Resolved"],
              ] as [FilterTab, string][]
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                className={`filter-pill${filter === key ? " is-active" : ""}`}
                onClick={() => setFilter(key)}
              >
                {label}
              </button>
            ))}
          </div>
        )}
      </div>

      {!items && !error && <p role="status" className="mt-3 muted">Loading complaints…</p>}
      {items?.length === 0 && (
        <div className="empty-register">
          <p className="text-[var(--subtle)]">Create a complaint to start tracking it.</p>
          <p className="muted empty-register-hint">
            Once created, you can attach order receipts, track company reply deadlines in IST, and generate escalation packages.
          </p>
          <button className={secondary} onClick={create}>
            New complaint
          </button>
        </div>
      )}
      {filteredItems && filteredItems.length > 0 && (
        <ul className="case-list">
          {filteredItems.map((item) => (
            <ComplaintRow key={item.id} item={item} open={(section) => onSelect(item.id, section)} />
          ))}
        </ul>
      )}
      {items && items.length > 0 && filteredItems && filteredItems.length === 0 && (
        <p className="muted mt-4">No complaints match this filter yet.</p>
      )}
      {error && (
        <p role="alert" className="mt-3 text-red-800">
          {error}
        </p>
      )}
      {!items && error && (
        <button
          className={secondary}
          onClick={() => {
            setError("");
            setAttempt((value) => value + 1);
          }}
        >
          Retry complaints
        </button>
      )}
      {more && (
        <button className={`${secondary} mt-5`} disabled={pending} onClick={() => void append()}>
          Load more complaints
        </button>
      )}
    </section>
  );
}

const subscribeHydration = () => () => {};
const clientSnapshot = () => true;
const serverSnapshot = () => false;

function DashboardWelcome({
  hydrated,
  account,
  onCreate,
}: {
  hydrated: boolean;
  account?: AccountInfo;
  onCreate: () => void;
}) {
  const storageKey = account ? `escaliora:display-name:${account.id}` : "escaliora:display-name";
  const defaultName = useMemo(() => deriveNameFromEmail(account?.email), [account?.email]);
  const [customName, setCustomName] = useState(() => {
    if (!hydrated) return "";
    try { return window.localStorage.getItem(storageKey)?.trim() || ""; } catch { return ""; }
  });
  const [editingName, setEditingName] = useState(false);
  const [draftName, setDraftName] = useState("");
  const [greetingMeta] = useState(() => hydrated ? getTimeGreeting() : { label: "Welcome back", today: "" });

  const displayName = customName || defaultName;

  function saveName(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = draftName.trim();
    setCustomName(cleaned);
    setEditingName(false);
    try {
      if (cleaned) window.localStorage.setItem(storageKey, cleaned);
      else window.localStorage.removeItem(storageKey);
    } catch {
      // Ignore storage errors.
    }
  }

  return (
    <section className="dash-welcome" aria-label="Workspace welcome">
      <div className="dash-welcome-copy">
        <div className="dash-welcome-meta">
          <span className="dash-time-pill">{greetingMeta.label}</span>
          {greetingMeta.today && <span className="dash-date">{greetingMeta.today} · IST</span>}
        </div>

        <div className="dash-greeting-row">
          <h1>Hi, {displayName}</h1>
          {!editingName && (
            <button
              type="button"
              className="dash-name-edit"
              onClick={() => {
                setDraftName(customName || displayName);
                setEditingName(true);
              }}
              title="Customize how your name appears"
            >
              Edit name
            </button>
          )}
        </div>

        {editingName && (
          <form className="dash-name-form" onSubmit={saveName}>
            <input
              type="text"
              value={draftName}
              onChange={(e) => setDraftName(e.target.value)}
              placeholder="Your name"
              maxLength={40}
              aria-label="Your display name"
              autoFocus
            />
            <button type="submit" className="btn btn-primary dash-name-btn">
              Save
            </button>
            <button
              type="button"
              className="btn btn-secondary dash-name-btn"
              onClick={() => setEditingName(false)}
            >
              Cancel
            </button>
          </form>
        )}

        <p className="dash-welcome-desc">
          ESCALIORA helps you record consumer complaints, organize receipts and screenshots in one private vault, monitor company reply deadlines in IST, and prepare citation-backed escalation letters or filing kits whenever a business fails to resolve your issue.
        </p>
      </div>

      <div className="dash-welcome-actions">
        <button onClick={onCreate} className={primary}>
          New complaint
        </button>
        <Link href="/guide" className={secondary}>
          How it works
        </Link>
      </div>
    </section>
  );
}

function WorkspaceStats({ cases }: { cases: Summary[] | null }) {
  const total = cases?.length ?? 0;
  const active =
    cases?.filter((c) => ["draft", "registered", "awaiting_response", "responded"].includes(c.status)).length ?? 0;
  const overdue = cases?.filter((c) => c.status === "overdue").length ?? 0;
  const escalated =
    cases?.filter((c) => ["escalation_drafting", "approved", "sent", "handed_off"].includes(c.status)).length ?? 0;
  const resolved = cases?.filter((c) => ["resolved", "closed"].includes(c.status)).length ?? 0;

  return (
    <section className="dash-stats" aria-label="Complaint summary">
      <div className="dash-stat-card">
        <span className="dash-stat-label">Total complaints</span>
        <strong className="dash-stat-value">{cases ? total : "—"}</strong>
        <span className="dash-stat-sub">Saved in your private register</span>
      </div>
      <div className="dash-stat-card">
        <span className="dash-stat-label">Active &amp; awaiting</span>
        <strong className="dash-stat-value">{cases ? active : "—"}</strong>
        <span className="dash-stat-sub">
          {overdue > 0 ? `${overdue} overdue needing review` : "Draft, registered, or awaiting reply"}
        </span>
      </div>
      <div className="dash-stat-card">
        <span className="dash-stat-label">In escalation</span>
        <strong className="dash-stat-value">{cases ? escalated : "—"}</strong>
        <span className="dash-stat-sub">Drafts, sent emails &amp; handoff kits</span>
      </div>
      <div className="dash-stat-card is-accent">
        <span className="dash-stat-label">Resolved / closed</span>
        <strong className="dash-stat-value">{cases ? resolved : "—"}</strong>
        <span className="dash-stat-sub">Completed case history retained</span>
      </div>
    </section>
  );
}

function DashboardBottomModules({ onCreate, hydrated }: { onCreate: () => void; hydrated: boolean }) {
  const [checked, setChecked] = useState<Record<string, boolean>>(() => {
    if (!hydrated) return {};
    try {
      const saved = JSON.parse(window.localStorage.getItem("escaliora:readiness-checklist") || "{}");
      return Object.fromEntries(checklistItems.map(item => [item.id, saved?.[item.id] === true]));
    } catch { return {}; }
  });

  function toggleItem(id: string) {
    const next = { ...checked, [id]: !checked[id] };
    setChecked(next);
    try { window.localStorage.setItem("escaliora:readiness-checklist", JSON.stringify(next)); }
    catch { /* The checklist remains usable when storage is unavailable. */ }
  }

  const completedCount = checklistItems.filter((item) => checked[item.id]).length;

  return (
    <div className="dash-lower">
      {/* 4-Stage Escalation Roadmap */}
      <section className="card dash-roadmap" aria-label="Escalation workflow overview">
        <div className="dash-section-head">
          <div>
            <span className="dash-eyebrow">Workflow blueprint</span>
            <h2>How your complaint moves forward</h2>
          </div>
          <Link href="/guide" className="text-link">
            Read full step-by-step guide
          </Link>
        </div>

        <ol className="dash-roadmap-grid">
          {escalationStages.map((stage) => (
            <li key={stage.num} className="dash-roadmap-item">
              <span className="dash-roadmap-num">{stage.num}</span>
              <h3>{stage.title}</h3>
              <p>{stage.text}</p>
            </li>
          ))}
        </ol>
      </section>

      {/* Two-column practical utility row */}
      <div className="dash-utility-grid">
        <section className="card dash-checklist" aria-label="Evidence readiness checklist">
          <div className="dash-section-head">
            <div>
              <span className="dash-eyebrow">Before you escalate</span>
              <h2>Evidence readiness checklist</h2>
            </div>
            <span className="count">
              {completedCount}/{checklistItems.length}
            </span>
          </div>
          <p className="muted dash-card-lead">
            Strong documentation speeds up resolution. Keep these items handy before drafting an escalation letter.
          </p>
          <ul className="dash-check-list">
            {checklistItems.map((item) => (
              <li key={item.id}>
                <label className={checked[item.id] ? "is-done" : ""}>
                  <input
                    type="checkbox"
                    checked={Boolean(checked[item.id])}
                    onChange={() => toggleItem(item.id)}
                  />
                  <span>{item.label}</span>
                </label>
              </li>
            ))}
          </ul>
        </section>

        <section className="card dash-channels" aria-label="Escalation channels">
          <div className="dash-section-head">
            <div>
              <span className="dash-eyebrow">Built-in pathways</span>
              <h2>Supported escalation channels</h2>
            </div>
          </div>
          <p className="muted dash-card-lead">
            Every step stays under your review — ESCALIORA prepares structured records and filing kits for manual handoff.
          </p>
          <div className="dash-channel-list">
            <div className="dash-channel-item">
              <strong>Company Grievance Officer</strong>
              <p>Citation-backed escalation letter with recipient verification and email preview before sending.</p>
            </div>
            <div className="dash-channel-item">
              <strong>National Consumer Helpline (NCH)</strong>
              <p>Structured complaint summary and docket tracking ready for NCH manual submission.</p>
            </div>
            <div className="dash-channel-item">
              <strong>e-Jagriti Filing Package</strong>
              <p>Indexed annexures, page previews, and an approved ZIP bundle ready for consumer commission filing.</p>
            </div>
          </div>
          <div className="dash-channel-cta">
            <button type="button" className={secondary} onClick={onCreate}>
              Start a new case
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}

function ComplaintDetail({
  caseId,
  initial,
  onDeleted,
}: {
  caseId: string;
  initial: Section;
  onDeleted: () => void;
}) {
  const [complaint, setComplaint] = useState<Complaint | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [section, setSection] = useState<Section>(initial);
  const [visited, setVisited] = useState<Partial<Record<Section, boolean>>>({ [initial]: true });
  function navigate(name: Section) {
    setVisited((previous) => ({ ...previous, [name]: true }));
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
      (value) => {
        if (!controller.signal.aborted) setComplaint(value);
      },
      (failure: unknown) => {
        if (!controller.signal.aborted) setError(messageFrom(failure));
      },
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
        const value = await requestApi<Complaint>(path, { signal: controller.signal });
        if (!controller.signal.aborted && value.status !== "awaiting_response") {
          setComplaint((current) => (current?.status === "awaiting_response" ? value : current));
          setTimelineRevision((revision) => revision + 1);
        }
      } catch {
        // A later poll retries when the connection returns.
      }
    }, 10000);
    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, [path, status, editing]);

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
    return error ? (
      <section className={card}>
        <p role="alert" className="mb-3 text-red-800">
          {error}
        </p>
        <button
          className={secondary}
          onClick={() => {
            setError("");
            setAttempt((value) => value + 1);
          }}
        >
          Retry complaint
        </button>
      </section>
    ) : (
      <p role="status">Loading complaint…</p>
    );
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

  const canDraft = ["escalation_drafting", "approved"].includes(complaint.status);
  const canPackage = ["sent", "handed_off"].includes(complaint.status);
  const nextSection = canDraft ? "Escalation draft" : canPackage ? "Case packages" : "Overview";
  function saved(value: Complaint) {
    setComplaint(value);
    refreshTimeline();
    if (value.status === "escalation_drafting" && value.status !== status) navigate("Escalation draft");
    if (value.status === "sent" && value.status !== status) navigate("Case packages");
  }
  return (
    <div className="detail-layout">
      <header className="detail-head">
        <div>
          <Status value={complaint.status} />
          <h1>{complaint.title}</h1>
          <p className="muted">{complaint.provider?.name}</p>
        </div>
      </header>
      <section className="case-brief" aria-label="What happened and next action">
        <div>
          <h2>{statusLabel(complaint.status)}</h2>
          <p>{nextActions[complaint.status]?.[0]}</p>
        </div>
        {nextSection !== "Overview" ? (
          <button
            className={primary}
            onClick={() => {
              navigate(nextSection);
              requestAnimationFrame(() =>
                document.querySelector<HTMLElement>(".section-content:not([hidden])")?.focus(),
              );
            }}
          >
            {nextActions[complaint.status][1]}
          </button>
        ) : complaint.status === "closed" ? (
          <a href="#activity-history" onClick={() => navigate("Overview")}>
            Activity history
          </a>
        ) : (
          <WorkflowPanel key={complaint.updated_at} complaint={complaint} saved={saved} />
        )}
      </section>
      <LiveTimeline complaint={complaint} revision={timelineRevision} />
      <nav className="section-nav" aria-label="Complaint sections">
        {sections.map((name) => (
          <button key={name} aria-current={section === name ? "page" : undefined} onClick={() => navigate(name)}>
            {name}
          </button>
        ))}
      </nav>
      {section === "Overview" && (
        <>
          {canPackage && <WorkflowPanel key={complaint.updated_at} complaint={complaint} saved={saved} />}
          {editing ? (
            <ComplaintForm
              complaint={complaint}
              onCancel={() => setEditing(false)}
              onSaved={(saved) => {
                setComplaint(saved);
                setEditing(false);
                refreshTimeline();
              }}
            />
          ) : (
            <section className={card}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <h2 className="min-w-0 break-words text-2xl font-semibold">Complaint details</h2>
                <div className="flex flex-wrap gap-2">
                  <button className={secondary} disabled={pending} onClick={() => setEditing(true)}>
                    Edit complaint
                  </button>
                  <button className={`${secondary} text-red-800`} disabled={pending} onClick={() => void remove()}>
                    Delete complaint
                  </button>
                </div>
              </div>
              {complaint.description && (
                <p className="mt-4 whitespace-pre-wrap break-words">{complaint.description}</p>
              )}
              <dl className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {details.map(([label, value]) => (
                  <div key={label}>
                    <dt className="text-sm text-[var(--subtle)]">{label}</dt>
                    <dd className="break-words font-medium">{value ?? "Missing"}</dd>
                  </div>
                ))}
              </dl>
              {error && (
                <p role="alert" className="mt-4 text-red-800">
                  {error}
                </p>
              )}
            </section>
          )}
        </>
      )}
      {visited.Evidence && (
        <div hidden={section !== "Evidence"}>
          <EvidencePanel caseId={caseId} onChanged={refreshTimeline} />
        </div>
      )}
      {visited["Escalation draft"] && (
        <div className="section-content" tabIndex={-1} hidden={section !== "Escalation draft"}>
          {complaint.status === "approved" && <CompanyEmail complaint={complaint} saved={saved} />}
          <DraftPanel key={complaint.updated_at} complaint={complaint} saved={saved} readOnly={!canDraft} />
        </div>
      )}
      {visited["Case packages"] && (
        <div className="section-content" tabIndex={-1} hidden={section !== "Case packages"}>
          {canPackage ? (
            <>
              <PackagePanel id={complaint.id} onChange={async () => saved(await requestApi<Complaint>(path))} />
              <NchPanel id={complaint.id} />
            </>
          ) : (
            <section className={card}>
              <h2>Case packages</h2>
              <p className="muted">Packages are available after the approved company email is sent.</p>
            </section>
          )}
        </div>
      )}
    </div>
  );
}

export function ComplaintWorkspace({ account }: { account?: AccountInfo }) {
  const hydrated = useSyncExternalStore(subscribeHydration, clientSnapshot, serverSnapshot);
  const [view, setView] = useState<{ kind: "list" | "create" } | { kind: "detail"; id: string; initial: Section }>({
    kind: "list",
  });
  const [loadedCases, setLoadedCases] = useState<Summary[] | null>(null);
  const back = () => setView({ kind: "list" });
  const open = (id: string, initial: Section = "Overview") => setView({ kind: "detail", id, initial });
  const create = () => setView({ kind: "create" });

  return (
    <div className="workspace-body">
      {view.kind === "list" ? (
        <>
          <DashboardWelcome key={String(hydrated) + (account?.id ?? "")} hydrated={hydrated} account={account} onCreate={create} />
          <WorkspaceStats cases={loadedCases} />
          <div className="dashboard-grid">
            <ComplaintList onSelect={open} create={create} onLoaded={setLoadedCases} />
            <div className="dashboard-rail">
              <Notifications open={open} />
              <aside className="card dash-tip-card" aria-label="Workspace privacy note">
                <span className="dash-eyebrow">Private casework</span>
                <h3>You approve every step</h3>
                <p className="muted">
                  Escalation letters, recipient emails, and filing ZIPs are never dispatched automatically. Export your full data archive anytime from <strong>My account</strong>.
                </p>
              </aside>
            </div>
          </div>
          <DashboardBottomModules key={String(hydrated)} hydrated={hydrated} onCreate={create} />
        </>
      ) : (
        <button onClick={back} className="back-link">
          Back to complaints
        </button>
      )}
      {view.kind === "create" && <ComplaintForm onSaved={(saved) => open(saved.id)} onCancel={back} />}
      {view.kind === "detail" && (
        <ComplaintDetail key={view.id} caseId={view.id} initial={view.initial} onDeleted={back} />
      )}
    </div>
  );
}
