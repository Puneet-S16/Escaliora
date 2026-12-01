"use client";

import { useState } from "react";
import { apiUrl, requestApi } from "../lib/api";
import { inputClass, messageFrom, secondary } from "../lib/complaints";

export function AccountControls({deleted}:{deleted:()=>void}) {
  const [confirming,setConfirming] = useState(false);
  const [password,setPassword] = useState("");
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState("");
  return <details className="mt-3"><summary className="cursor-pointer">Account data</summary>
    <div className="mt-3 grid gap-3">
      <a className="underline" href={apiUrl("/account/export")} download>Export my data and original evidence (ZIP)</a>
      <p>Download approved filing packages from their complaint.</p>
      {!confirming ? <button className={secondary} onClick={()=>setConfirming(true)}>Delete account</button> :
        <form className="space-y-3" onSubmit={async e=>{
          e.preventDefault();setBusy(true);setError("");
          try {
            await requestApi("/account",{method:"DELETE",headers:{"Content-Type":"application/json"},body:JSON.stringify({password})});
            deleted();
          } catch (err) {setError(messageFrom(err));} finally {setBusy(false);setPassword("");}
        }}>
          <p>This permanently removes your account, complaints, evidence and saved packages from the app.</p>
          <label>Confirm your password<input className={inputClass} required type="password" autoComplete="current-password"
            value={password} onChange={e=>setPassword(e.target.value)}/></label>
          <button className={secondary} disabled={busy}>Permanently delete my account</button>
          <button type="button" className={secondary} disabled={busy} onClick={()=>{setConfirming(false);setPassword("");setError("");}}>Cancel</button>
          {error && <p role="alert">{error}</p>}
        </form>}
    </div>
  </details>;
}
