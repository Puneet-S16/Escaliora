"use client";

import { useState } from "react";
import { requestApi } from "../lib/api";
import { card, type Complaint, inputClass, messageFrom, primary, secondary } from "../lib/complaints";

type Preview = {
  approval: string;
  draft_version: number;
  route: string;
  message: {sender: string; recipient: string; reply_to: string; subject: string; body: string};
};

export function CompanyEmail({complaint, saved}: {complaint: Complaint; saved: (c: Complaint) => void}) {
  const [recipient, setRecipient] = useState("");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const path = "/complaints/" + complaint.id;
  async function submit() {
    setBusy(true);
    setError("");
    try {
      const options = {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify(preview ? {recipient, approval: preview.approval} : {recipient}),
      };
      if (preview) {
        await requestApi(path + "/company-email/send", options);
        saved(await requestApi<Complaint>(path));
      } else {
        setPreview(await requestApi<Preview>(path + "/company-email/preview", options));
      }
    } catch (e) {
      setError(messageFrom(e));
      setPreview(null);
    } finally {
      setBusy(false);
    }
  }
  return <section className={card}>
    <h2 className="text-lg font-semibold">Email the company grievance officer</h2>
    <form onSubmit={e => {e.preventDefault(); void submit();}}>
      <fieldset disabled={busy} className="space-y-3">
        <label>Confirmed grievance officer email
          <input type="email" required className={inputClass} value={recipient}
            onChange={e => {setRecipient(e.target.value); setPreview(null);}} />
        </label>
        {preview && <div>
          <h3>Version {preview.draft_version}</h3>
          <p>From {preview.message.sender}</p><p>To {preview.message.recipient}</p>
          <p>Reply to {preview.message.reply_to}</p><p>Subject: {preview.message.subject}</p>
          <p className="whitespace-pre-wrap break-words">{preview.message.body}</p>
          <p>Delivery through {preview.route}.</p>
        </div>}
        <button className={preview ? primary : secondary}>{preview ? "Approve and send this email" : "Preview email"}</button>
      </fieldset>
    </form>
    {error && <p role="alert">{error}</p>}
  </section>;
}
