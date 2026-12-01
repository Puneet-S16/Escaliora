"use client";
import {useEffect,useRef} from "react";
const steps = [
  ["Create a complaint", "Choose New complaint. Name the company and describe what happened, including what you want the company to do."],
  ["Add proof", "Open Evidence and upload your receipts, emails or screenshots. Preview each file and use Edit complaint to confirm the details."],
  ["Track the reply", "Mark the complaint registered, then start awaiting a response. Check the deadline and use Record response when the company replies."],
  ["Take it further if needed", "Start company escalation. Review the sources, approve the draft and preview the company email. After the Mailpit demonstration, prepare and approve the files for manual handoff."],
];
export function Guide() {
  const rail=useRef<HTMLOListElement>(null);
  useEffect(()=>{
    const list=rail.current;
    if(!list)return;
    function update(){
      if(!list)return;
      const first=list.firstElementChild!.getBoundingClientRect();
      const last=list.lastElementChild!.getBoundingClientRect();
      const length=last.top-first.top;
      list.style.setProperty("--rail-length",length+"px");
      list.style.setProperty("--fill",Math.min(length,Math.max(0,innerHeight*.55-first.top-28))+"px");
    }
    update();const observer=new ResizeObserver(update);observer.observe(list);
    window.addEventListener("scroll",update,{passive:true});window.addEventListener("resize",update);
    return ()=>{observer.disconnect();window.removeEventListener("scroll",update);window.removeEventListener("resize",update);};
  },[]);
  return <section id="how-it-works" className="guide-band"><div className="shell guide-grid">
    <div className="guide-intro"><h2>How it works</h2><p>From your first receipt to a reviewed case package, follow your complaint one step at a time.</p></div><ol ref={rail}>{steps.map(([title,body])=><li key={title}><h3>{title}</h3><p>{body}</p></li>)}</ol>
  </div></section>;
}
