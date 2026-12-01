export const PAGE_SIZE = 30;
export const primary = "btn btn-primary";
export const secondary = "btn btn-secondary";
export const inputClass = "control";
export const card = "card";

export type Summary = { id: string; title: string; status: string; updated_at: string };
export type Complaint = Summary & {
  description: string | null;
  complaint_date: string | null;
  company_reference: string | null;
  purchase_state: string | null;
  purchase_district: string | null;
  provider: { name: string } | null;
  transaction: {
    product_name: string | null;
    purchase_date: string | null;
    amount_paid: string | null;
    reference: string | null;
    seller_contact: string | null;
  } | null;
  deadline: { due_at: string; revision: number } | null;
};
export type Evidence = {
  id: string;
  name: string;
  mime_type: string;
  size_bytes: number;
  sha256: string;
  preview_pages: number;
  uploaded_at: string;
};
export type TimelineEvent = { id: string; kind: string; occurred_at: string };

const readableDate = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata", dateStyle: "medium", timeStyle: "short",
});
const dateInput = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit",
  hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});
export function formatInstant(value: string) {
  return readableDate.format(new Date(value));
}

export function indiaDatetimeInput(value?: string) {
  if (!value) return "";
  const parts = Object.fromEntries(dateInput.formatToParts(new Date(value)).map(({ type, value }) => [type, value]));
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`;
}

export function messageFrom(error: unknown) {
  return error instanceof Error && !(error instanceof TypeError)
    ? error.message
    : "Could not connect. Try again.";
}

export function statusLabel(status: string) {
  return status.charAt(0).toUpperCase() + status.slice(1).replaceAll("_", " ");
}
