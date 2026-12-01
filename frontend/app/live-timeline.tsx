"use client";
import {useEffect,useState} from "react";
import {requestApi} from "../lib/api";
import {card,formatInstant,messageFrom,statusLabel,type Complaint,type TimelineEvent} from "../lib/complaints";
import {activeReply,milestones,relativeDue} from "../lib/progress";

export function Deadline({complaint}:{complaint:Complaint}) {
  const [now,setNow]=useState(()=>Date.now());
  useEffect(()=>{const timer=setInterval(()=>setNow(Date.now()),60000);return ()=>clearInterval(timer);},[]);
  const due=complaint.deadline?.due_at;
  return <div className="due-box"><small>Company response due</small>
    {activeReply(complaint.status) && due ? <><time dateTime={due}>{formatInstant(due)} IST</time><strong>{relativeDue(due,now)}</strong></> :
      <><strong>No active deadline</strong>{due && <small>Previous deadline: {formatInstant(due)} IST</small>}</>}
  </div>;
}
export function LiveTimeline({complaint,revision}:{complaint:Complaint;revision:number}) {
  const [events,setEvents]=useState<TimelineEvent[]|null>(null);
  const [error,setError]=useState("");
  const [retry,setRetry]=useState(0);
  const [limit,setLimit]=useState(20);
  useEffect(()=>{
    const controller=new AbortController();
    async function load(){
      const all:TimelineEvent[]=[];
      for(let offset=0;;offset+=100){
        const page=await requestApi<TimelineEvent[]>(`/complaints/${complaint.id}/timeline?limit=100&offset=${offset}`,{signal:controller.signal});
        all.push(...page);
        if(page.length<100)break;
      }
      if(!controller.signal.aborted){setEvents(Array.from(new Map(all.map(e=>[e.id,e])).values()));setError("");}
    }
    void load().catch(e=>{if(!controller.signal.aborted)setError(messageFrom(e));});
    return ()=>controller.abort();
  },[complaint.id,revision,retry]);
  return <section className={card} aria-label="Complaint timeline"><h2>Complaint timeline</h2>
    {error && <p role="alert">{error} <button onClick={()=>setRetry(n=>n+1)}>Retry history</button></p>}
    {!events && !error && <p role="status">Loading milestones…</p>}
    {events && <><ol className="live-track">{milestones(complaint.status,events).map(s=>
      <li key={s.label} data-stage={s.state}><span aria-hidden="true" className="stage-dot">{s.state==="Completed"?"✓":""}</span>
        <small>{s.state}</small><b>{s.label}</b>{s.time && <time dateTime={s.time}>{formatInstant(s.time)} IST</time>}
        {s.label==="Company reply" && <Deadline complaint={complaint}/>}</li>)}</ol>
      <details id="activity-history"><summary>Activity history</summary><ol className="event-log">{events.slice(0,limit).map(e=>
        <li key={e.id}><strong>{statusLabel(e.kind)}</strong> <time dateTime={e.occurred_at}>{formatInstant(e.occurred_at)} IST</time></li>)}</ol>
        {events.length>limit && <button className="btn btn-secondary" onClick={()=>setLimit(n=>n+20)}>Load earlier events</button>}
      </details></>}
    {!events && <Deadline complaint={complaint}/>}
  </section>;
}
