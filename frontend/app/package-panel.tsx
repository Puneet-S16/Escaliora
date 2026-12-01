"use client";

import { useEffect, useState } from "react";
import { apiUrl, requestApi } from "../lib/api";
import { card, type Evidence, messageFrom, primary, secondary } from "../lib/complaints";

type Archive = {
  approved: boolean; version: string; files: {name:string; size:number; pages:number}[];
  filing_notice: {text:string;url:string} | null;
  mail: {sender:string;recipient:string;subject:string;body:string;reply_to:string} | null;
};

export function PackagePanel({id,onChange}:{id:string;onChange:()=>Promise<void>}) {
  const [target,setTarget] = useState("nch");
  const [items,setItems] = useState<Evidence[]>([]);
  const [selected,setSelected] = useState<string[]>([]);
  const [archive,setArchive] = useState<Archive | null>(null);
  const [busy,setBusy] = useState(false);
  const [failure,setFailure] = useState(false);
  const [message,setMessage] = useState("");
  const [reload,setReload] = useState(0);
  const [reviewed,setReviewed] = useState(false);
  const base = "/complaints/"+id;
  const path = base+"/packages/"+target;
  useEffect(() => {
    const c = new AbortController();
    async function load() {
      const all: Evidence[] = [];
      for (;;) {
        const rows = await requestApi<Evidence[]>(base+"/evidence?limit=100&offset="+all.length,{signal:c.signal});
        all.push(...rows);
        if (rows.length < 100) break;
      }
      if (!c.signal.aborted) setItems(all);
    }
    void load().catch(e => {if (!c.signal.aborted) {setFailure(true);setMessage(messageFrom(e));}});
    return () => c.abort();
  },[base,reload]);
  async function act(action:string) {
    setBusy(true); setMessage(""); setFailure(false);
    try {
      const options = {method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify(action === "prepare" ? {evidence:selected} : {version:archive?.version})};
      if (action === "handoff") {
        await requestApi(path+"/handoff",options); await onChange(); setMessage("Manual handoff recorded.");
      } else if (action === "send") {
        await requestApi(path+"/send",options); await onChange(); setMessage("Demonstration email captured in Mailpit. Complete any NCH handoff manually.");
      } else {
        setArchive(await requestApi<Archive>(path+"/"+action,options));
      }
    } catch (e) {setFailure(true);setMessage(messageFrom(e)); setArchive(null);} finally {setBusy(false);}
  }
  function reset() {setArchive(null); setReviewed(false); setMessage("");}
  return <section className={card}><h2 className="text-lg font-semibold">Case package</h2><p className="muted">Preview the files to check the wording and evidence. Approval unlocks the ZIP download. You submit the files yourself on the official portal.</p>
    <fieldset disabled={busy} className="space-y-3">
      <label>Destination <select value={target} onChange={e=>{reset();setTarget(e.target.value);}}>
        <option value="nch">National Consumer Helpline</option><option value="ejagriti">e-Jagriti</option>
      </select></label>
      <fieldset><legend>Evidence to include</legend>{items.map(i=><label key={i.id} className="block">
        <input type="checkbox" checked={selected.includes(i.id)} onChange={e=>{
          reset(); setSelected(e.target.checked ? [...selected,i.id] : selected.filter(v=>v!==i.id));
        }}/> {i.name}</label>)}</fieldset>
      <button className={archive ? secondary : primary} onClick={()=>{reset();void act("prepare");}}>Prepare package for review</button>
      {archive && <div className="space-y-3">
        {archive.filing_notice && <p>{archive.filing_notice.text} <a href={archive.filing_notice.url} target="_blank" rel="noreferrer" className="underline">Official Act, section 69</a></p>}
        <p>Review the files and check that each evidence page is readable.</p>
        <ul>{archive.files.map(f=><li key={f.name} className="break-words">{f.name} ({f.size} bytes){" "}
          {Array.from({length:f.pages},(_,i)=><a className="mr-2 underline" key={i} target="_blank" rel="noreferrer"
            href={apiUrl(path+"/preview")+"?"+new URLSearchParams({name:f.name,page:String(i+1),version:archive.version})}>
            {f.name.endsWith(".pdf") ? "Page "+(i+1) : "View text"}</a>)}</li>)}</ul>
        {!archive.approved && <><label className="block"><input type="checkbox" checked={reviewed}
          onChange={e=>setReviewed(e.target.checked)}/> I checked the wording, attachments and readability.</label>
          <button className={primary} disabled={!reviewed} onClick={()=>void act("approve")}>Approve this package</button></>}
        {archive.approved && <div className="space-y-3">
          <a className="btn btn-primary inline-block" href={apiUrl(path+"/download")+"?version="+archive.version}>Download approved ZIP</a>
          {archive.mail && <><p>From {archive.mail.sender}, to {archive.mail.recipient}, reply to {archive.mail.reply_to}</p>
            <p>{archive.mail.subject}</p><p>{archive.mail.body}</p><p>Attachment: nch-package.zip. Mailpit captures this demonstration email locally.</p>
            <button className={primary} onClick={()=>void act("send")}>Approve demonstration email to Mailpit</button></>}
          <a className="block underline" href={target==="nch"?"https://consumerhelpline.gov.in":"https://e-jagriti.gov.in"}
            target="_blank" rel="noreferrer">Open official portal for manual registration</a>
          <button className={secondary} onClick={()=>void act("handoff")}>Record completed manual handoff</button>
        </div>}
      </div>}
    </fieldset>{message && <div role={failure?"alert":"status"}>{message} <button className={secondary} onClick={()=>{setReload(n=>n+1);setMessage("");}}>Refresh evidence</button></div>}
  </section>;
}
