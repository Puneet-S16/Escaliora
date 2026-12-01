"use client";

import { useEffect, useState, useSyncExternalStore, type FormEvent } from "react";
import { ApiError, requestApi } from "../lib/api";
import { card, inputClass, primary, secondary } from "../lib/complaints";
import { Footer, Landing } from "./landing";
import { AccountControls } from "./account-controls";
import { ComplaintWorkspace } from "./complaint-workspace";

type Account = { id: string; email: string };
type Session = { kind: "loading" | "anonymous" } | { kind: "active"; account: Account } | { kind: "error" };

function subscribeHash(refresh: () => void) {
  window.addEventListener("hashchange", refresh);
  return () => window.removeEventListener("hashchange", refresh);
}

export default function Home() {
  const [session, setSession] = useState<Session>({ kind: "loading" });
  const [loadAttempt, setLoadAttempt] = useState(0);
  const hash = useSyncExternalStore(subscribeHash, () => window.location.hash, () => "");
  const mode = hash === "#start" ? "signup" : "login";
  const showAuth = hash === "#start" || hash === "#signin";

  useEffect(() => {
    if (session.kind !== "anonymous") return;
    if (showAuth) document.querySelector<HTMLInputElement>(".auth-layout input")?.focus();
    if (hash === "#how-it-works") document.getElementById("how-it-works")?.scrollIntoView();
  }, [hash, showAuth, session.kind]);

  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    requestApi<Account>("/auth/me", { signal: controller.signal }).then(
      (account) => setSession({ kind: "active", account }),
      (failure: unknown) => {
        if (controller.signal.aborted) return;
        const anonymous = failure instanceof ApiError && failure.status === 401;
        setSession({ kind: anonymous ? "anonymous" : "error" });
      },
    );
    return () => controller.abort();
  }, [loadAttempt]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const fields = new FormData(event.currentTarget);
    setPending(true);
    setError("");
    try {
      const account = await requestApi<Account>(`/auth/${mode}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: fields.get("email"), password: fields.get("password") }),
      });
      setSession({ kind: "active", account });
    } catch (failure) {
      setError(failure instanceof ApiError ? failure.message : "Could not connect. Try again.");
    } finally {
      setPending(false);
    }
  }

  async function signOut() {
    if (pending) return;
    setPending(true);
    setError("");
    try {
      await requestApi<void>("/auth/logout", { method: "POST" });
      window.location.hash = "";
      setSession({ kind: "anonymous" });
    } catch (failure) {
      setError(failure instanceof ApiError ? failure.message : "Could not sign out. Try again.");
    } finally {
      setPending(false);
    }
  }

  return (
    <>
      <main
        id="workspace"
        className={session.kind === "anonymous" && !showAuth ? "public-page" : "shell workspace"}
        tabIndex={-1}
      >
        {session.kind === "loading" && <p role="status">Checking your session…</p>}
        {session.kind === "error" && (
          <section className="space-y-4">
            <h1 className="text-2xl font-semibold">Unable to load your session</h1>
            <button
              className={secondary}
              onClick={() => {
                setSession({ kind: "loading" });
                setLoadAttempt((attempt) => attempt + 1);
              }}
            >
              Try again
            </button>
          </section>
        )}
        {session.kind === "active" && (
          <>
            <details className="account-menu">
              <summary>My account</summary>
              <div className="account-sheet">
                <p className="font-semibold">{session.account.email}</p>
                <AccountControls
                  deleted={() => {
                    window.location.hash = "";
                    setSession({ kind: "anonymous" });
                  }}
                />
                <button className={secondary} disabled={pending} onClick={signOut}>
                  {pending ? "Signing out…" : "Sign out"}
                </button>
                {error && <p role="alert">{error}</p>}
              </div>
            </details>
            <ComplaintWorkspace account={session.account} />
          </>
        )}
        {session.kind === "anonymous" && !showAuth && (
          <>
            <div className="shell public-nav">
              <a href="#how-it-works">How it works</a>
              <a className="btn btn-secondary" href="#signin">
                Sign in
              </a>
            </div>
            <Landing />
          </>
        )}
        {session.kind === "anonymous" && showAuth && (
          <div className="auth-layout">
            <section className={card}>
              <a href="#" className="back-link">
                Back to introduction
              </a>
              <h1>{mode === "signup" ? "Create your account" : "Sign in"}</h1>
              <p className="muted mt-2">Access your complaints, evidence and escalation drafts on this computer.</p>
              <form key={mode} onSubmit={submit} className="mt-6 grid gap-5">
                <label className="block font-medium">
                  Email
                  <input className={inputClass} type="email" name="email" autoComplete="email" required maxLength={254} />
                </label>
                <label className="block font-medium">
                  Password
                  <input
                    className={inputClass}
                    type="password"
                    name="password"
                    required
                    minLength={12}
                    maxLength={256}
                    autoComplete={mode === "signup" ? "new-password" : "current-password"}
                    aria-describedby={mode === "signup" ? "password-help" : undefined}
                  />
                  {mode === "signup" && (
                    <span id="password-help" className="mt-2 block text-sm font-normal text-[var(--subtle)]">
                      Use at least 12 characters.
                    </span>
                  )}
                </label>
                {error && (
                  <p className="text-sm text-red-800" role="alert">
                    {error}
                  </p>
                )}
                <button className={primary} type="submit" disabled={pending}>
                  {pending ? "Please wait…" : mode === "signup" ? "Create account" : "Sign in"}
                </button>
              </form>
              <button
                type="button"
                className="mt-5 text-sm font-semibold text-[var(--accent)] underline underline-offset-4"
                disabled={pending}
                onClick={() => {
                  setError("");
                  window.location.hash = mode === "signup" ? "signin" : "start";
                }}
              >
                {mode === "signup" ? "Already have an account? Sign in" : "Create an account"}
              </button>
            </section>
          </div>
        )}
      </main>
      {session.kind === "active" && <Footer compact />}
      {session.kind === "anonymous" && <Footer />}
    </>
  );
}
