"use client";

import Image from "next/image";
import { type FormEvent, useEffect, useState } from "react";
import { fetchApi, requestApi } from "../lib/api";
import { card, type Evidence, formatInstant, inputClass, messageFrom, PAGE_SIZE, primary, secondary } from "../lib/complaints";

function EvidencePreview({ item }: { item: Evidence }) {
  const [page, setPage] = useState(1);
  const [attempt, setAttempt] = useState(0);
  const [preview, setPreview] = useState<{ image: string } | { text: string } | { error: string } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    let url: string | undefined;
    async function load() {
      try {
        const response = await fetchApi(`/evidence/${item.id}/preview?page=${page}`, { signal: controller.signal });
        if (response.headers.get("Content-Type")?.startsWith("image/png")) {
          const image = await response.blob();
          if (controller.signal.aborted) return;
          url = URL.createObjectURL(image);
          setPreview({ image: url });
        } else {
          const text = await response.text();
          if (!controller.signal.aborted) setPreview({ text });
        }
      } catch (failure) {
        if (!controller.signal.aborted) setPreview({ error: messageFrom(failure) });
      }
    }
    void load();
    return () => {
      controller.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [item.id, page, attempt]);

  function goTo(newPage: number) {
    setPreview(null);
    setPage(newPage);
  }

  return (
    <div className="mt-3 rounded-lg bg-[var(--canvas)] p-4">
      {!preview && <p role="status">Loading preview…</p>}
      {preview && "error" in preview && (
        <div className="space-y-3">
          <p role="alert" className="text-red-800">{preview.error}</p>
          <button className={secondary} onClick={() => { setPreview(null); setAttempt((value) => value + 1); }}>Retry preview</button>
        </div>
      )}
      {preview && "image" in preview && (
        <Image src={preview.image} unoptimized alt={`Preview of ${item.name}, page ${page}`}
          width={1400} height={1400} className="mx-auto h-auto max-h-[72vh] w-auto max-w-full object-contain" />
      )}
      {preview && "text" in preview && (
        <pre className="max-h-[55vh] overflow-auto whitespace-pre-wrap break-words font-mono text-sm">{preview.text}</pre>
      )}
      {item.preview_pages > 1 && (
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <button className={secondary} disabled={page === 1} onClick={() => goTo(page - 1)}>Previous page</button>
          <p aria-live="polite">Page {page} of {item.preview_pages}</p>
          <button className={secondary} disabled={page === item.preview_pages} onClick={() => goTo(page + 1)}>Next page</button>
        </div>
      )}
    </div>
  );
}

export function EvidencePanel({ caseId, onChanged }: { caseId: string; onChanged: () => void }) {
  const [items, setItems] = useState<Evidence[] | null>(null);
  const [more, setMore] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [previewId, setPreviewId] = useState<string | null>(null);
  const base = `/complaints/${caseId}/evidence`;

  useEffect(() => {
    const controller = new AbortController();
    requestApi<Evidence[]>(`${base}?limit=${PAGE_SIZE}`, { signal: controller.signal }).then(
      (files) => {
        if (controller.signal.aborted) return;
        setItems(files);
        setMore(files.length === PAGE_SIZE);
      },
      (failure: unknown) => { if (!controller.signal.aborted) setError(messageFrom(failure)); },
    );
    return () => controller.abort();
  }, [base, attempt]);

  async function append() {
    if (pending || !items) return;
    setPending(true);
    setError("");
    try {
      const files = await requestApi<Evidence[]>(`${base}?limit=${PAGE_SIZE}&offset=${items.length}`);
      setItems([...items, ...files]);
      setMore(files.length === PAGE_SIZE);
    } catch (failure) {
      setError(messageFrom(failure));
    } finally {
      setPending(false);
    }
  }

  const [notice,setNotice] = useState("");

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setNotice("");
    const form = event.currentTarget;
    const file = new FormData(form).get("file");
    if (!(file instanceof File) || !file.name || pending) return;
    setPending(true);
    setError("");
    try {
      const saved = await requestApi<Evidence>(base, {
        method: "POST",
        headers: { "X-Evidence-Name": encodeURIComponent(file.name), "X-Evidence-Size": String(file.size) },
        body: file,
      });
      setItems((files) => [saved, ...(files ?? [])]);
      form.reset();
      setNotice("Evidence uploaded: "+saved.name);
      onChanged();
    } catch (failure) {
      setError(messageFrom(failure));
    } finally {
      setPending(false);
    }
  }

  async function remove(item: Evidence) {
    if (pending || !window.confirm(`Delete ${item.name} from this complaint?`)) return;
    setPending(true);
    setError("");
    try {
      await requestApi<void>(`/evidence/${item.id}`, { method: "DELETE" });
      setNotice("Evidence deleted: "+item.name);
      if (previewId === item.id) setPreviewId(null);
      setItems((files) => files?.filter((file) => file.id !== item.id) ?? []);
      onChanged();
    } catch (failure) {
      setError(messageFrom(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <section className={card}>
      <h2 className="text-lg font-semibold">Evidence</h2>
      {notice && <p className="success-note" role="status">{notice}</p>}
      {!items && !error && <p className="mt-3" role="status">Loading evidence…</p>}
      {items?.length === 0 && <p className="mt-3 text-[var(--subtle)]">No evidence uploaded yet.</p>}
      {items && (
        <>
          <ul className="mt-3 divide-y divide-[var(--line)]">
            {items.map((item) => (
              <li key={item.id} className="py-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="break-words font-medium">{item.name}</p>
                    <p className="text-sm text-[var(--subtle)]">{item.size_bytes.toLocaleString("en-IN")} bytes · {formatInstant(item.uploaded_at)}</p>
                    <details className="mt-2 text-sm">
                      <summary className="cursor-pointer font-medium">SHA-256 hash</summary>
                      <code className="break-all">{item.sha256}</code>
                    </details>
                  </div>
                  <div className="flex gap-2">
                    <button className={secondary} onClick={() => setPreviewId(previewId === item.id ? null : item.id)}>
                      {previewId === item.id ? "Hide preview" : "Preview"}
                    </button>
                    <button className={secondary} disabled={pending} onClick={() => void remove(item)}>Delete</button>
                  </div>
                </div>
                {previewId === item.id && <EvidencePreview item={item} />}
              </li>
            ))}
          </ul>
          {more && <button className={secondary} disabled={pending} onClick={() => void append()}>Load more evidence</button>}
          <form className="mt-5 flex flex-wrap items-end gap-3 border-t border-[var(--line)] pt-4" onSubmit={upload}>
            <label className="min-w-0 flex-1">Choose a PDF, image, EML, TXT or DOCX file
              <input name="file" type="file" accept=".pdf,.png,.jpg,.jpeg,.webp,.tif,.tiff,.eml,.txt,.docx"
                required className={inputClass} disabled={pending} />
            </label>
            <button type="submit" disabled={pending} className={primary}>{pending ? "Working…" : "Upload evidence"}</button>
          </form>
        </>
      )}
      {error && <p role="alert" className="mt-3 text-red-800">{error}</p>}
      {!items && error && <button className={secondary} onClick={() => { setError(""); setAttempt((value) => value + 1); }}>Retry evidence list</button>}
    </section>
  );
}
