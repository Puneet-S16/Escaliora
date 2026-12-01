"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Guide } from "./guide-content";

const summary =
  "Start with what happened. Add your receipt or screenshots. Track the company’s reply. If the problem is still open, prepare a letter and download the documents you need to take it further.";

function ScrollSummary() {
  const ref = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el || !window.matchMedia) return;
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    let frame = 0;
    function update() {
      frame = 0;
      if (!el) return;
      const fraction = (innerHeight * 0.85 - el.getBoundingClientRect().top) / (innerHeight * 0.65);
      Array.from(el.children).forEach((word, i) =>
        word.classList.toggle("lit", !media.matches && i < el.children.length * fraction),
      );
    }
    function schedule() {
      if (!frame) frame = requestAnimationFrame(update);
    }
    schedule();
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    media.addEventListener("change", schedule);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      media.removeEventListener("change", schedule);
    };
  }, []);
  return (
    <section className="summary-band">
      <div className="shell">
        <div className="summary-eyebrow">
          <span>What ESCALIORA does</span>
          <span className="summary-eyebrow-rule" aria-hidden="true" />
        </div>
        <h2 className="sr-only">What ESCALIORA does</h2>
        <p ref={ref}>
          <span className="sr-only">{summary}</span>
          {summary.split(" ").map((word, i) => (
            <span aria-hidden="true" key={i}>
              {word}{" "}
            </span>
          ))}
        </p>
      </div>
    </section>
  );
}

export function Landing() {
  return (
    <>
      <section className="shell public-hero">
        <div>
          <span className="hero-kicker">Consumer complaint workspace · India</span>
          <h1>Know what to do next with your complaint.</h1>
          <p>
            Keep your receipts in one place, track when the company should reply, and get your documents ready if you need to take the complaint further.
          </p>
          <div className="hero-actions">
            <a className="btn btn-primary" href="#start">
              Start a complaint
            </a>
            <a className="btn btn-secondary" href="#how-it-works">
              See how it works
            </a>
          </div>
          <div className="hero-trust-row" aria-label="Workspace principles">
            <span>IST deadline tracking</span>
            <span>Evidence vault</span>
            <span>Human-approved escalation</span>
          </div>
        </div>
        <figure className="sample-envelope">
          <div className="sample-sheet">
            <figcaption>Sample complaint</figcaption>
            <h2>Desk lamp never arrived</h2>
            <div className="sample-receipt">
              <span aria-hidden="true">▤</span> Order receipt attached
            </div>
            <ol className="sample-track">
              <li>Created</li>
              <li>Registered</li>
              <li>Awaiting reply</li>
            </ol>
            <div className="sample-due">
              <small>Company response due</small>
              <strong>8 December 2026 · 5:00 pm IST</strong>
            </div>
          </div>
        </figure>
      </section>
      <ScrollSummary />
      <Guide />
      <section className="final-action">
        <div className="shell final-action-inner">
          <div>
            <span className="final-action-eyebrow">Ready when you are</span>
            <h2>Ready to record your complaint?</h2>
            <p className="final-action-copy">
              Organize your proof, set a company response deadline, and keep every escalation document in one place.
            </p>
          </div>
          <a className="btn btn-primary final-action-cta" href="#start">
            Start a complaint
          </a>
        </div>
      </section>
    </>
  );
}

export function Footer({ compact = false }: { compact?: boolean }) {
  const [email, setEmail] = useState("");
  const [subscribed, setSubscribed] = useState(false);

  function handleSubscribe(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!email.trim()) return;
    setSubscribed(true);
    setEmail("");
  }

  return (
    <footer className={compact ? "alt-footer is-workspace" : "alt-footer"}>
      <div className="shell alt-footer-inner">
        {/* Main Grid: Briefing Signup + 3 Structured Nav Columns (ALTITUDE-inspired in Escaliora palette) */}
        <div className="alt-footer-grid">
          <div className="alt-footer-brand">
            <span className="alt-footer-eyebrow">Consumer Rights Dispatch</span>
            <h3>Clear escalation guides, zero fluff.</h3>
            <p className="alt-footer-desc">
              Practical checklists for preserving receipts, tracking grievance deadlines in IST, and preparing manual handoff packages when companies stall.
            </p>

            {!subscribed ? (
              <form onSubmit={handleSubscribe} className="alt-footer-form" aria-label="Consumer rights updates">
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Enter your email"
                  aria-label="Email for consumer rights updates"
                />
                <button type="submit" className="btn btn-primary alt-footer-submit">
                  <span>Subscribe</span>
                  <svg
                    width="15"
                    height="15"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                  >
                    <line x1="5" y1="12" x2="19" y2="12" />
                    <polyline points="12 5 19 12 12 19" />
                  </svg>
                </button>
              </form>
            ) : (
              <div className="alt-footer-confirmed" role="status">
                <svg
                  width="16"
                  height="16"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <polyline points="20 6 9 17 4 12" />
                </svg>
                <span>You&apos;re on the list. We only send practical consumer-rights guides.</span>
              </div>
            )}
          </div>

          <nav className="alt-footer-columns" aria-label="Footer">
            <div className="alt-footer-col">
              <span className="alt-footer-col-title">Workflow</span>
              <ul>
                <li>
                  <Link href="/guide">How it works</Link>
                </li>
                <li>
                  <a href={compact ? "#workspace" : "#start"}>
                    {compact ? "Complaint register" : "Start a complaint"}
                  </a>
                </li>
                <li>
                  <Link href="/guide#how-it-works">Evidence &amp; receipts</Link>
                </li>
                <li>
                  <Link href="/guide#how-it-works">Deadline tracking</Link>
                </li>
                <li>
                  <Link href="/guide#how-it-works">Case packages</Link>
                </li>
              </ul>
            </div>

            <div className="alt-footer-col">
              <span className="alt-footer-col-title">Escalation</span>
              <ul>
                <li>
                  <Link href="/guide">Company grievance email</Link>
                </li>
                <li>
                  <Link href="/guide">Approved legal citations</Link>
                </li>
                <li>
                  <Link href="/guide">NCH manual handoff</Link>
                </li>
                <li>
                  <Link href="/guide">e-Jagriti filing kit</Link>
                </li>
                {!compact && (
                  <li>
                    <a href="#signin">Sign in to workspace</a>
                  </li>
                )}
              </ul>
            </div>

            <div className="alt-footer-col alt-footer-standards">
              <span className="alt-footer-col-title">Standards</span>
              <div className="alt-footer-meta-list">
                <p>IST · Deadline Tracking</p>
                <p>Private · Owner-Scoped</p>
                <p>Verified · Source Citations</p>
                <p>Manual · Human Approval</p>
              </div>
            </div>
          </nav>
        </div>

        {/* Giant Full-Width Watermark Wordmark (ALTITUDE signature) */}
        <div className="alt-footer-wordmark-wrap" aria-hidden="true">
          <span className="alt-footer-wordmark">ESCALIORA</span>
        </div>

        {/* Bottom Sub-footer Bar */}
        <div className="alt-footer-bottom">
          <div>© {new Date().getFullYear()} ESCALIORA. All rights reserved.</div>
          <div className="alt-footer-bottom-meta">
            <span>Consumer Complaint Workspace</span>
            <span aria-hidden="true">·</span>
            <span>Private &amp; Human-Approved</span>
          </div>
        </div>
      </div>
    </footer>
  );
}
