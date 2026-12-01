"use client";

import { useEffect, useState } from "react";
import { requestApi } from "../lib/api";
import { card, type Complaint, messageFrom, primary, secondary, statusLabel } from "../lib/complaints";

type Source = {citation:string; passage:string; metadata:{title:string; url:string; version:string; location:string; applicability:string}};
type Draft = {digest:string;version:number;approved:boolean;confirmed:Record<string,string>;facts:string[];sources:Source[];citations:string[];remedy:string};
type Corpus = {digest:string;manifest:{documents:{title:string;version:string}[]}};
function json(method:string,data:object) {
  return {method,headers:{"Content-Type":"application/json"},body:JSON.stringify(data)};
}
export function DraftPanel({complaint,saved,readOnly=false}:{readOnly?:boolean;complaint:Complaint;saved:(value:Complaint)=>void}) {
  const path = "/complaints/"+complaint.id;
  const [draft,setDraft]=useState<Draft|null>(null);
  const [corpora,setCorpora]=useState<Corpus[]>([]);
  const [approved,setApproved]=useState("");
  const [review,setReview]=useState<{id:string;rows:Source[]}|null>(null);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [reload,setReload]=useState(0);
  useEffect(()=>{
    const abort=new AbortController();
    const options={signal:abort.signal};
    Promise.all([requestApi<Draft|null>(path+"/draft",options),
      requestApi<{approved:string|null;available:Corpus[]}>("/source-corpora",options)]).then(([d,c])=>{
      if(!abort.signal.aborted){setDraft(d);setCorpora(c.available);setApproved(c.approved??"");setError("");}
    }).catch(e=>{if(!abort.signal.aborted)setError(messageFrom(e));}).finally(()=>{if(!abort.signal.aborted)setLoading(false);});
    return ()=>abort.abort();
  },[path,reload]);
  async function work(fn:()=>Promise<void>){
    setBusy(true);setError("");try{await fn();}catch(e){setError(messageFrom(e));}finally{setBusy(false);}
  }
  async function refresh(value:Draft){
    setDraft(value);saved(await requestApi<Complaint>(path));
  }
  return <section className={card}><h2 className="text-lg font-semibold">Company escalation draft</h2>
    <fieldset disabled={busy} className="mt-3 space-y-4">
      {loading && <p role="status">Loading draft and sources…</p>}
      {readOnly && !loading && !error && !draft && <p>No saved escalation draft. Start company escalation to prepare one.</p>}
      {!readOnly && !loading && corpora.length===0 && <p>Official sources are awaiting preparation.</p>}
      {!readOnly && corpora.map(c=><div key={c.digest}>
        <button className={secondary} onClick={()=>void work(async()=>{
          const rows=await requestApi<Source[]>("/source-corpora/"+c.digest);
          setReview({id:c.digest,rows});
        })}>Review source set {c.digest.slice(0,12)}</button>
        {approved===c.digest&&" Approved"}
      </div>)}
      {review && <div><h3>Passages in this source version</h3>
        <div className="max-h-80 overflow-auto">{review.rows.map(s=><div key={s.citation}>
          <a href={s.metadata.url} target="_blank" rel="noreferrer">{s.metadata.title}</a>
          <p>{s.metadata.version} · {s.metadata.location} · {s.metadata.applicability}</p><blockquote>{s.passage}</blockquote>
        </div>)}</div>
        <button className={primary} onClick={()=>void work(async()=>{
          await requestApi("/source-approval",json("PUT",{version:review.id}));
          setApproved(review.id);setReview(null);setReload(n=>n+1);
        })}>Approve these sources for my drafts</button>
      </div>}
      {!readOnly && approved && <button className={secondary} onClick={()=>void work(async()=>refresh(await requestApi<Draft>(
        path+"/draft/manual",json("POST",{version:approved}))))}>{draft?"Start a fresh local draft":"Prepare local draft"}</button>}
      {draft && <div><h3>Version {draft.version} · {readOnly?"Saved draft":draft.approved?"Approved":"Awaiting review"}</h3>
        <article className="my-3 border-y py-3"><p>Dear Grievance Officer,</p>
          {draft.facts.map(k=><p key={k}>{statusLabel(k)}: {draft.confirmed[k]}</p>)}
          {draft.citations.map((id,i)=>{const s=draft.sources.find(p=>p.citation===id);return s &&
            <p key={id}>{s.passage} <a href={s.metadata.url} target="_blank" rel="noreferrer">[{i+1}] {s.metadata.title}, {s.metadata.location}</a></p>;})}
          <p>{draft.remedy}</p></article>
        {!readOnly && !draft.citations.length&&<p>Choose up to five supporting passages below.</p>}
        {!readOnly && <form key={draft.digest} onSubmit={e=>{
          e.preventDefault();const data=new FormData(e.currentTarget);
          void work(async()=>refresh(await requestApi<Draft>(path+"/draft",json("PUT",{
            version:draft.digest,facts:data.getAll("facts"),citations:data.getAll("citations"),remedy:data.get("remedy")}))));
        }}><fieldset><legend>Include confirmed facts</legend>
          {Object.keys(draft.confirmed).map(k=><label className="block" key={k}><input type="checkbox" name="facts" value={k} defaultChecked={draft.facts.includes(k)}/> {statusLabel(k)}</label>)}</fieldset>
          <fieldset><legend>Include legal passages</legend>{draft.sources.map(s=><label className="block" key={s.citation}>
            <input type="checkbox" name="citations" value={s.citation} defaultChecked={draft.citations.includes(s.citation)}/> {s.metadata.title} · {s.metadata.location}: {s.passage}</label>)}</fieldset>
          <label>Requested outcome <select name="remedy" defaultValue={draft.remedy}>{["Please review and respond.","I request a refund.","I request a replacement.","I request repair."].map(r=><option key={r}>{r}</option>)}</select></label>
          <button className={secondary}>Save new version</button>
        </form>}
        {!readOnly && !draft.approved&&<button className={primary} onClick={()=>void work(async()=>refresh(await requestApi<Draft>(path+"/draft/approve",json("POST",{version:draft.digest}))))}>Approve saved version {draft.version}</button>}
      </div>}
    </fieldset>{error&&<div role="alert">{error} <button className={secondary} onClick={()=>setReload(n=>n+1)}>Reload draft</button></div>}</section>;
}
