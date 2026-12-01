"use client";
import Link from "next/link";
import { useEffect, useRef } from "react";
import { Guide } from "./guide-content";

const summary = "Start with what happened. Add your receipt or screenshots. Track the company’s reply. If the problem is still open, prepare a letter and download the documents you need to take it further.";

function ScrollSummary() {
  const ref=useRef<HTMLParagraphElement>(null);
  useEffect(()=>{
    const el=ref.current;
    if (!el || !window.matchMedia) return;
    const media=window.matchMedia("(prefers-reduced-motion: reduce)");
    let frame=0;
    function update() {
      frame=0;
      if (!el) return;
      const fraction=(innerHeight*.85-el.getBoundingClientRect().top)/(innerHeight*.65);
      Array.from(el.children).forEach((word,i)=>word.classList.toggle("lit",!media.matches && i<el.children.length*fraction));
    }
    function schedule() { if (!frame) frame=requestAnimationFrame(update); }
    schedule(); window.addEventListener("scroll",schedule,{passive:true});window.addEventListener("resize",schedule);media.addEventListener("change",schedule);
    return ()=>{cancelAnimationFrame(frame);window.removeEventListener("scroll",schedule);window.removeEventListener("resize",schedule);media.removeEventListener("change",schedule);};
  },[]);
  return <section className="summary-band"><div className="shell"><h2>What ESCALIORA does</h2><p ref={ref}><span className="sr-only">{summary}</span>{summary.split(" ").map((word,i)=><span aria-hidden="true" key={i}>{word} </span>)}</p></div></section>;
}
export function Landing() {
  return <>
    <section className="shell public-hero"><div><h1>Know what to do next with your complaint.</h1>
      <p>Keep your receipts in one place, track when the company should reply, and get your documents ready if you need to take the complaint further.</p>
      <div className="hero-actions"><a className="btn btn-primary" href="#start">Start a complaint</a><a className="btn btn-secondary" href="#how-it-works">See how it works</a></div>
    </div><figure className="sample-envelope"><div className="sample-sheet"><figcaption>Sample complaint</figcaption>
      <h2>Desk lamp never arrived</h2><div className="sample-receipt"><span aria-hidden="true">▤</span> Order receipt attached</div>
      <ol className="sample-track"><li>Created</li><li>Registered</li><li>Awaiting reply</li></ol>
      <div className="sample-due"><small>Company response due</small><strong>8 December 2026 · 5:00 pm IST</strong></div></div></figure></section>
    <ScrollSummary/><Guide/><section className="final-action"><div className="shell"><h2>Ready to record your complaint?</h2><a className="btn btn-primary" href="#start">Start a complaint</a></div></section>
  </>;
}
export function Footer({compact=false}:{compact?:boolean}) {
  return <footer className={compact?"compact-foot":"public-foot"}><div className="shell foot-grid"><div>
    <strong className="wordmark">ESCALIORA</strong>{!compact && <p>Your private workspace for consumer complaints, evidence and manual escalation.</p>}</div>
    <nav aria-label="Footer">{compact ? <Link href="/guide">How it works</Link> : <><div><strong>Getting started</strong><a href="/guide">How it works</a><a href="#start">Start a complaint</a></div><div><strong>Your workspace</strong><a href="#signin">Sign in</a></div></>}</nav>
  </div></footer>;
}
