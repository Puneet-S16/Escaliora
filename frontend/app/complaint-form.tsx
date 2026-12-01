"use client";

import { type FormEvent, useState } from "react";
import { requestApi } from "../lib/api";
import { card, type Complaint, indiaDatetimeInput, inputClass, messageFrom, primary, secondary } from "../lib/complaints";

export function ComplaintForm({ complaint, onSaved, onCancel }: {
  complaint?: Complaint;
  onSaved: (complaint: Complaint) => void;
  onCancel: () => void;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const form = new FormData(event.currentTarget);
    const read = (field: string) => String(form.get(field) ?? "").trim() || null;
    const provider = read("provider");
    const deadline = read("deadline");
    const transaction = {
      product_name: read("product"),
      purchase_date: read("purchaseDate"),
      amount_paid: read("amount"),
      reference: read("orderReference"),
      seller_contact: read("sellerContact"),
    };
    const input = {
      title: read("title"),
      description: read("description"),
      complaint_date: read("complaintDate"),
      company_reference: read("companyReference"),
      purchase_state: read("state"),
      purchase_district: read("district"),
      provider: provider ? { name: provider } : null,
      transaction: Object.values(transaction).some(Boolean) ? transaction : null,
      deadline: deadline ? { due_at: `${deadline}:00+05:30` } : null,
    };
    setPending(true);
    setError("");
    try {
      const saved = await requestApi<Complaint>(complaint ? `/complaints/${complaint.id}` : "/complaints", {
        method: complaint ? "PATCH" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(input),
      });
      onSaved(saved);
    } catch (failure) {
      setError(messageFrom(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <form className={card} onSubmit={submit}>
      <h2 className="text-lg font-semibold">{complaint ? "Edit complaint" : "New complaint"}</h2>
      <div className="mt-5 grid gap-5 sm:grid-cols-2">
        <label className="sm:col-span-2">Complaint title
          <input name="title" required maxLength={200} defaultValue={complaint?.title} className={inputClass} />
        </label>
        <label className="sm:col-span-2">What happened?
          <textarea name="description" rows={4} maxLength={12000} defaultValue={complaint?.description ?? ""} className={inputClass} />
        </label>
        <label>Company
          <input name="provider" maxLength={200} defaultValue={complaint?.provider?.name} className={inputClass} />
        </label>
        <label>Original complaint date
          <input name="complaintDate" type="date" defaultValue={complaint?.complaint_date ?? ""} className={inputClass} />
        </label>
        <label>Company complaint reference
          <input name="companyReference" maxLength={120} defaultValue={complaint?.company_reference ?? ""} className={inputClass} />
        </label>
        <label>Response deadline (India time)
          <input name="deadline" type="datetime-local" defaultValue={indiaDatetimeInput(complaint?.deadline?.due_at)} className={inputClass} />
        </label>
      </div>
      <fieldset className="mt-6 border-t border-[var(--line)] pt-5">
        <legend className="pr-3 font-semibold">Purchase details</legend>
        <div className="grid gap-5 sm:grid-cols-2">
          <label>Product or service
            <input name="product" maxLength={200} defaultValue={complaint?.transaction?.product_name ?? ""} className={inputClass} />
          </label>
          <label>Purchase date
            <input name="purchaseDate" type="date" defaultValue={complaint?.transaction?.purchase_date ?? ""} className={inputClass} />
          </label>
          <label>Amount paid (INR)
            <input name="amount" type="number" min="0" max="999999999999.99" step="0.01" defaultValue={complaint?.transaction?.amount_paid ?? ""} className={inputClass} />
          </label>
          <label>Order or transaction reference
            <input name="orderReference" maxLength={120} defaultValue={complaint?.transaction?.reference ?? ""} className={inputClass} />
          </label>
          <label className="sm:col-span-2">Email or mobile registered with the seller
            <input name="sellerContact" maxLength={254} defaultValue={complaint?.transaction?.seller_contact ?? ""} className={inputClass} />
          </label>
          <label>Purchase state
            <input name="state" maxLength={120} defaultValue={complaint?.purchase_state ?? ""} className={inputClass} />
          </label>
          <label>Purchase district
            <input name="district" maxLength={120} defaultValue={complaint?.purchase_district ?? ""} className={inputClass} />
          </label>
        </div>
      </fieldset>
      <p>Check the values against your evidence before saving. Saved values become the confirmed facts for your draft.</p>
      {error && <p role="alert" className="mt-4 text-red-800">{error}</p>}
      <div className="mt-6 flex flex-wrap gap-3">
        <button className={primary} disabled={pending} type="submit">{pending ? "Saving…" : "Save complaint"}</button>
        <button className={secondary} disabled={pending} type="button" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}
