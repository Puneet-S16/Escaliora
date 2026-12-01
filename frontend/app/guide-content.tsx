"use client";

import { useEffect, useRef, useState } from "react";

type Step = {
  number: string;
  tag: string;
  title: string;
  body: string;
  icon: "complaint" | "proof" | "track" | "escalate";
};

const steps: Step[] = [
  {
    number: "01",
    tag: "Step One",
    title: "Create a complaint",
    body: "Choose New complaint. Name the company and describe what happened, including what you want the company to do.",
    icon: "complaint",
  },
  {
    number: "02",
    tag: "Step Two",
    title: "Add proof",
    body: "Open Evidence and upload your receipts, emails or screenshots. Preview each file and use Edit complaint to confirm the details.",
    icon: "proof",
  },
  {
    number: "03",
    tag: "Step Three",
    title: "Track the reply",
    body: "Mark the complaint registered, then start awaiting a response. Check the deadline and use Record response when the company replies.",
    icon: "track",
  },
  {
    number: "04",
    tag: "Step Four",
    title: "Take it further if needed",
    body: "Start company escalation. Review the sources, approve the draft and preview the company email. After the Mailpit demonstration, prepare and approve the files for manual handoff.",
    icon: "escalate",
  },
];

function StepIcon({ kind }: { kind: Step["icon"] }) {
  const shared = {
    width: 18,
    height: 18,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.8,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
  };
  if (kind === "complaint") {
    return (
      <svg {...shared}>
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
        <polyline points="14 2 14 8 20 8" />
        <line x1="8" y1="13" x2="16" y2="13" />
        <line x1="8" y1="17" x2="13" y2="17" />
      </svg>
    );
  }
  if (kind === "proof") {
    return (
      <svg {...shared}>
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
        <polyline points="9 12 11 14 15 10" />
      </svg>
    );
  }
  if (kind === "track") {
    return (
      <svg {...shared}>
        <circle cx="12" cy="12" r="9" />
        <polyline points="12 7 12 12 15.5 14" />
      </svg>
    );
  }
  return (
    <svg {...shared}>
      <path d="M22 2 11 13" />
      <polygon points="22 2 15 22 11 13 2 9 22 2" />
    </svg>
  );
}

export function Guide() {
  const railRef = useRef<HTMLOListElement>(null);
  const fillRef = useRef<HTMLDivElement>(null);
  const cardRefs = useRef<(HTMLLIElement | null)[]>([]);
  const [activeIndex, setActiveIndex] = useState(0);
  const [revealed, setRevealed] = useState<boolean[]>([true, false, false, false]);

  useEffect(() => {
    const list = railRef.current;
    if (!list) return;

    const media = window.matchMedia?.("(prefers-reduced-motion: reduce)");
    let targetProgress = 0;
    let currentProgress = 0;
    let rafId = 0;

    function computeTarget() {
      if (!list) return 0;
      const rect = list.getBoundingClientRect();
      const start = window.innerHeight * 0.72;
      const end = window.innerHeight * 0.35;
      const total = Math.max(1, rect.height - (start - end));
      const raw = (start - rect.top) / Math.max(1, rect.height * 0.82);
      const clamped = Math.max(0, Math.min(1, raw));

      // Determine active step based on card positions
      let nextActive = 0;
      cardRefs.current.forEach((node, idx) => {
        if (!node) return;
        const cRect = node.getBoundingClientRect();
        if (cRect.top <= window.innerHeight * 0.58) {
          nextActive = idx;
        }
      });
      setActiveIndex((prev) => (prev === nextActive ? prev : nextActive));
      void total;
      return clamped;
    }

    function applyFill(value: number) {
      if (fillRef.current) {
        fillRef.current.style.transform = `scaleY(${value.toFixed(4)})`;
      }
    }

    function tick() {
      rafId = 0;
      if (media?.matches) {
        currentProgress = 1;
        applyFill(1);
        return;
      }
      const diff = targetProgress - currentProgress;
      if (Math.abs(diff) < 0.0015) {
        currentProgress = targetProgress;
        applyFill(currentProgress);
        return;
      }
      currentProgress += diff * 0.14;
      applyFill(currentProgress);
      rafId = requestAnimationFrame(tick);
    }

    function onScroll() {
      targetProgress = computeTarget();
      if (media?.matches) {
        applyFill(1);
        return;
      }
      if (!rafId) rafId = requestAnimationFrame(tick);
    }

    // Reveal cards cleanly on scroll into viewport (ALTITUDE Blueprint entrance)
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const idx = Number((entry.target as HTMLElement).dataset.stepIndex);
          if (!Number.isNaN(idx)) {
            setRevealed((prev) => {
              if (prev[idx]) return prev;
              const next = [...prev];
              next[idx] = true;
              return next;
            });
          }
        });
      },
      { threshold: 0.2 },
    );

    cardRefs.current.forEach((el) => {
      if (el) io.observe(el);
    });

    rafId = requestAnimationFrame(() => { rafId = 0; onScroll(); });
    const resizeObserver = new ResizeObserver(onScroll);
    resizeObserver.observe(list);
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    media?.addEventListener("change", onScroll);

    return () => {
      if (rafId) cancelAnimationFrame(rafId);
      io.disconnect();
      resizeObserver.disconnect();
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      media?.removeEventListener("change", onScroll);
    };
  }, []);

  function jumpToStep(index: number) {
    cardRefs.current[index]?.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth", block: "center" });
  }

  return (
    <section id="how-it-works" className="blueprint-band">
      <div className="shell blueprint-grid">
        {/* Left Sticky Column (ALTITUDE Blueprint style in Escaliora palette) */}
        <div className="blueprint-left">
          <div className="blueprint-sticky">
            <div className="blueprint-eyebrow-row">
              <span className="blueprint-eyebrow">The Blueprint</span>
              <span className="blueprint-eyebrow-rule" aria-hidden="true" />
            </div>

            <h2>How it works</h2>

            <p className="blueprint-lead">
              From your first receipt to a reviewed case package, follow your complaint one clear step at a time.
            </p>

            {/* Step progress indicator */}
            <div className="blueprint-progress-pill" aria-label={`Currently viewing step ${activeIndex + 1} of ${steps.length}`}>
              <span className="blueprint-progress-label">
                Step 0{activeIndex + 1} / 0{steps.length}
              </span>
              <div className="blueprint-dots" role="tablist" aria-label="Jump to step">
                {steps.map((step, idx) => (
                  <button
                    key={step.number}
                    type="button"
                    className={`blueprint-dot${idx <= activeIndex ? " is-reached" : ""}${idx === activeIndex ? " is-current" : ""}`}
                    aria-label={`Jump to step ${step.number}: ${step.title}`}
                    onClick={() => jumpToStep(idx)}
                  />
                ))}
              </div>
            </div>

            {/* Preparation / Control Guarantee Card (ALTITUDE-inspired) */}
            <div className="blueprint-guarantee">
              <div className="blueprint-guarantee-tag">Human-in-the-loop guarantee</div>
              <p>
                Nothing is sent without your sign-off. You verify every receipt, approve every legal citation, and review the full email or filing package before taking action.
              </p>
            </div>
          </div>
        </div>

        {/* Right Column: 4 Numbered Steps with Spring Scroll Progress Rail */}
        <div className="blueprint-right">
          <div className="blueprint-rail-track" aria-hidden="true" />
          <div ref={fillRef} className="blueprint-rail-fill" aria-hidden="true" />

          <ol ref={railRef} className="blueprint-steps">
            {steps.map((step, idx) => {
              const isReached = idx <= activeIndex;
              const isCurrent = idx === activeIndex;
              const isVisible = revealed[idx];
              return (
                <li
                  key={step.number}
                  ref={(el) => {
                    cardRefs.current[idx] = el;
                  }}
                  data-step-index={idx}
                  className={`blueprint-step${isVisible ? " is-visible" : ""}${isReached ? " is-reached" : ""}${isCurrent ? " is-current" : ""}`}
                >
                  {/* Node Circle on Vertical Rail */}
                  <div className="blueprint-node" aria-hidden="true">
                    <span className="blueprint-node-core" />
                  </div>

                  {/* Step Card */}
                  <div className="blueprint-card">
                    <div className="blueprint-card-top">
                      <div className="blueprint-card-meta">
                        <span className="blueprint-icon-badge">
                          <StepIcon kind={step.icon} />
                        </span>
                        <span className="blueprint-step-tag">{step.tag}</span>
                      </div>
                      <span className="blueprint-step-num" aria-hidden="true">
                        {step.number}
                      </span>
                    </div>

                    <h3>{step.title}</h3>
                    <p>{step.body}</p>
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      </div>
    </section>
  );
}
