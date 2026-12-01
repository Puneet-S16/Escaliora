"use client";

import { useEffect, useState } from "react";
import { requestApi } from "../lib/api";
import { card, inputClass, messageFrom, primary, secondary } from "../lib/complaints";

type Details = {
  company: string; industry: string; category: string; nature: string; state: string;
  district: string; value_band: string; description: string; expectation: string;
  company_complaint: boolean; reference: string;
};
type Rules = {
  whatsapp: string; industries: string[]; categories: Record<string,string[]>; nature_options: string[];
  expectation: string[]; value_bands: string[]; options_observed_on: string;
};
type Kit = {details: Details; rules: Rules; confirmed: boolean; revision: string; docket: string | null};

function ManualKit({id}: {id: string}) {
  const path = "/complaints/" + id;
  const [kit,setKit] = useState<Kit>();
  const [fields,setFields] = useState<Details>();
  const [docket,setDocket] = useState("");
  const [busy,setBusy] = useState(false);
  const [message,setMessage] = useState("");
  const [retry,setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    requestApi<Kit>(path+"/nch-kit",{signal:controller.signal}).then(value => {
      if (!controller.signal.aborted) {
        setKit(value); setFields(value.details); setDocket(value.docket ?? ""); setMessage("");
      }
    }).catch(e => {if (!controller.signal.aborted) setMessage(messageFrom(e));});
    return () => controller.abort();
  },[path,retry]);
  if (!kit || !fields) return <div role="status">{message || "Loading kit..."} {message &&
    <button className={secondary} onClick={() => setRetry(n => n+1)}>Retry</button>}</div>;
  const rules = kit.rules;
  const current = kit.confirmed && fields === kit.details;
  function copy(value: string, label: string) {
    return <button type="button" disabled={!current || !value} className={secondary}
      onClick={() => navigator.clipboard.writeText(value).then(() => setMessage("Copied "+label))
        .catch(() => setMessage("Clipboard unavailable. Select and copy the confirmed text."))}>Copy {label}</button>;
  }
  function entry(key: Exclude<keyof Details,"company_complaint">, label: string, options: string[] = []) {
    if (!fields) return null;
    return <div><label>{label}<input className={inputClass} list={"options-"+key} value={fields[key]}
      required={key !== "reference"} onChange={e => setFields({...fields,[key]:e.target.value})}/></label>
      <datalist id={"options-"+key}>{options.map(value => <option key={value} value={value}/>)}</datalist>
      {copy(fields[key],label)}</div>;
  }
  async function save(endpoint: string, payload: object) {
    setBusy(true); setMessage("");
    try {
      const options = {method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)};
      if (endpoint === "/nch-kit") {
        const updated = await requestApi<Kit>(path+endpoint,options);
        setKit(updated); setFields(updated.details); setMessage("Kit confirmed.");
      } else {
        await requestApi(path+endpoint,options); setMessage("Grievance number saved.");
      }
    } catch (e) {setMessage(messageFrom(e));} finally {setBusy(false);}
  }
  return <>
    <a className="underline" href={rules.whatsapp} target="_blank" rel="noreferrer">Open NCH WhatsApp</a>
    <p>Choose your language, then Register Grievance. Suggestions reflect partial observations on {rules.options_observed_on}. Enter the exact option visible in your chat.</p>
    <form onSubmit={e => {e.preventDefault(); void save("/nch-kit",{...fields,revision:kit.revision});}}>
      <fieldset disabled={busy} className="space-y-4">
        {entry("company","Company")}{entry("industry","Industry",rules.industries)}
        {entry("category","Category",rules.categories[fields.industry] ?? [])}
        {entry("nature","Nature of grievance",rules.nature_options)}
        {entry("state","Purchase state")}{entry("district","Purchase district")}
        {entry("value_band","Product value",rules.value_bands)}
        <label>Description<textarea required value={fields.description} className={inputClass}
          onChange={e => setFields({...fields,description:e.target.value})}/></label>{copy(fields.description,"description")}
        <p>Check that your selected documents are readable. WhatsApp accepts up to three files of 3 MB each in PNG, JPG, JPEG, DOC or PDF format.</p>
        {entry("expectation","Expected resolution",rules.expectation)}
        <label><input type="checkbox" checked={fields.company_complaint}
          onChange={e => setFields({...fields,company_complaint:e.target.checked,reference:e.target.checked ? fields.reference : ""})}/> Complaint made to company</label>
        {copy(fields.company_complaint ? "Yes" : "No","company complaint answer")}
        {fields.company_complaint && <>{entry("reference","Company complaint number")}
          {copy(fields.reference.replace(/[^0-9]/g,""),"digits only")}</>}
        <button className={primary}>Confirm these kit values</button>
      </fieldset>
    </form>
    <form onSubmit={e => {e.preventDefault(); void save("/nch-docket",{number:docket});}}>
      <label>NCH grievance number<input required className={inputClass} value={docket} onChange={e => setDocket(e.target.value)}/></label>
      <button className={secondary} disabled={busy || !current}>Save grievance number</button>
    </form><p role="status">{message}</p>
  </>;
}

export function NchPanel({id}: {id: string}) {
  const [open,setOpen] = useState(false);
  return <section className={card}><h2 className="text-lg font-semibold">National Consumer Helpline</h2>
    {open ? <ManualKit id={id}/> : <button className={secondary} onClick={() => setOpen(true)}>
      My complaint is still unresolved. Prepare the NCH kit</button>}
  </section>;
}
