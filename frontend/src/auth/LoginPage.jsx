import { ArrowLeft, ArrowRight, Check, Loader2, Mail, ShieldCheck } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Navigate } from "react-router-dom";
import { Segmented, btn, field } from "../components/ui.jsx";
import { useAuth } from "./AuthProvider.jsx";
import { supabase } from "./supabase.js";

const RESEND_AFTER = 60; // seconds; Supabase allows one code per email per minute

export function Logo({ className = "" }) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-fuchsia-500 to-indigo-500 shadow-md shadow-fuchsia-500/25">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true">
          <path d="M8 7a5 5 0 1 0 0 10c3 0 5-3.5 8-6.5" /><path d="M16 17a5 5 0 1 0 0-10c-1.4 0-2.6.7-3.6 1.6" />
        </svg>
      </span>
      <span className="text-[15px] font-semibold tracking-tight">Hireloop</span>
    </span>
  );
}

function GoogleIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true">
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z" />
      <path fill="#FF3D00" d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z" />
      <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z" />
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z" />
    </svg>
  );
}

// Six boxes for the emailed code; paste fills them all.
function CodeInput({ value, onChange, onDone, disabled }) {
  const refs = useRef([]);
  const digits = value.padEnd(6, " ").slice(0, 6).split("");
  useEffect(() => { refs.current[0]?.focus(); }, []);
  const set = (i, d) => {
    const next = (value.slice(0, i) + d + value.slice(i + 1)).replace(/\s/g, "").slice(0, 6);
    onChange(next);
    if (d && i < 5) refs.current[i + 1]?.focus();
    if (next.length === 6) onDone(next);
  };
  return (
    <div className="flex gap-2" onPaste={(e) => {
      const t = e.clipboardData.getData("text").replace(/\D/g, "").slice(0, 6);
      if (t) { e.preventDefault(); onChange(t); refs.current[Math.min(t.length, 5)]?.focus(); if (t.length === 6) onDone(t); }
    }}>
      {digits.map((d, i) => (
        <input key={i} ref={(el) => (refs.current[i] = el)} value={d.trim()} disabled={disabled}
          inputMode="numeric" autoComplete={i === 0 ? "one-time-code" : "off"} maxLength={1} aria-label={`Digit ${i + 1}`}
          onChange={(e) => set(i, e.target.value.replace(/\D/g, "").slice(-1))}
          onKeyDown={(e) => { if (e.key === "Backspace" && !d.trim() && i > 0) refs.current[i - 1]?.focus(); }}
          className="h-12 w-full min-w-0 animate-pop rounded-xl border border-slate-300 bg-surface text-center text-lg font-semibold tabular-nums text-slate-900 transition focus:border-indigo-500 focus:outline-none focus:ring-4 focus:ring-indigo-500/15"
          style={{ animationDelay: `${i * 40}ms` }} />
      ))}
    </div>
  );
}

// Friendlier words for Supabase auth errors.
function explain(err, mode) {
  const m = (err?.message || "").toLowerCase();
  if (m.includes("signups not allowed") || m.includes("user not found"))
    return mode === "signin" ? "No account with this email yet. Switch to Sign up." : err.message;
  if (m.includes("rate limit") || m.includes("security purposes") || err?.status === 429)
    return "Too many codes asked for. Wait a minute and try again, or continue with Google.";
  if (m.includes("expired") || m.includes("invalid")) return "That code is wrong or has expired. Check it, or send a new one.";
  return err?.message || "Something went wrong. Try again.";
}

// The dark side panel: what Hireloop does, with a small picture of it (no made-up numbers).
function Showcase() {
  return (
    <div className="relative hidden h-full overflow-hidden rounded-[2rem] bg-[#0b0b10] p-10 text-white lg:flex lg:flex-col">
      <div aria-hidden="true" className="pointer-events-none absolute -right-24 -top-24 h-96 w-96 rounded-full bg-fuchsia-600/30 blur-[90px]" />
      <div aria-hidden="true" className="pointer-events-none absolute -bottom-32 -left-20 h-96 w-96 rounded-full bg-indigo-600/30 blur-[90px]" />
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 opacity-[0.07]"
        style={{ backgroundImage: "linear-gradient(white 1px, transparent 1px), linear-gradient(90deg, white 1px, transparent 1px)", backgroundSize: "48px 48px",
          maskImage: "radial-gradient(ellipse 80% 70% at 60% 30%, black, transparent)", WebkitMaskImage: "radial-gradient(ellipse 80% 70% at 60% 30%, black, transparent)" }} />

      {/* a small picture of the product */}
      <div className="relative mx-auto mt-6 w-full max-w-md flex-1">
        <div className="absolute left-0 top-4 w-60 animate-fade-up rounded-2xl border border-white/10 bg-white/[0.06] p-4 backdrop-blur-md" style={{ animationDelay: "150ms" }}>
          <p className="text-[11px] uppercase tracking-wider text-white/50">ATS score</p>
          <div className="mt-2 flex items-center gap-3">
            <svg viewBox="0 0 64 64" className="h-14 w-14 -rotate-90">
              <circle cx="32" cy="32" r="26" fill="none" stroke="rgba(255,255,255,.1)" strokeWidth="6" />
              <circle cx="32" cy="32" r="26" fill="none" stroke="url(#g)" strokeWidth="6" strokeLinecap="round" strokeDasharray="163" strokeDashoffset="26" />
              <defs><linearGradient id="g"><stop offset="0" stopColor="#d946ef" /><stop offset="1" stopColor="#6366f1" /></linearGradient></defs>
            </svg>
            <div>
              <p className="text-2xl font-semibold tabular-nums">84</p>
              <p className="text-xs text-emerald-400">+16 after tailoring</p>
            </div>
          </div>
        </div>
        <div className="absolute right-0 top-28 w-56 animate-fade-up rounded-2xl border border-white/10 bg-white/[0.06] p-4 backdrop-blur-md" style={{ animationDelay: "300ms" }}>
          <p className="text-[11px] uppercase tracking-wider text-white/50">Job keywords</p>
          <div className="mt-2 flex flex-wrap gap-1.5 text-[11px]">
            {["Java", "Spring Boot", "PostgreSQL", "REST APIs"].map((k) => (
              <span key={k} className="inline-flex items-center gap-1 rounded-md bg-emerald-400/15 px-1.5 py-0.5 text-emerald-300"><Check size={10} /> {k}</span>
            ))}
            <span className="rounded-md border border-dashed border-white/20 px-1.5 py-0.5 text-white/60">Docker</span>
          </div>
        </div>
        <div className="absolute bottom-6 left-10 w-64 animate-fade-up rounded-2xl border border-white/10 bg-white/[0.06] p-4 backdrop-blur-md" style={{ animationDelay: "450ms" }}>
          <p className="text-[11px] uppercase tracking-wider text-white/50">Applied · follow up in 3 days</p>
          <p className="mt-1.5 text-sm font-medium">Software Engineer I</p>
          <p className="text-xs text-white/50">Tailored resume attached</p>
        </div>
      </div>

      <div className="relative mt-8">
        <h2 className="text-3xl font-semibold leading-tight tracking-tight">
          A resume in every job's<br />
          <span className="bg-gradient-to-r from-fuchsia-400 to-indigo-400 bg-clip-text text-transparent">own words.</span>
        </h2>
        <p className="mt-3 max-w-md text-sm leading-relaxed text-white/60">
          Paste a job, get an ATS-friendly resume tailored to it, see exactly what to fix, and track every
          application in one place. Built for students and freshers.
        </p>
        <ul className="mt-5 space-y-2 text-sm text-white/80">
          {["Never adds a skill you don't have", "Free to start: tailored resumes every month", "Your resume stays private to you"].map((t) => (
            <li key={t} className="flex items-center gap-2">
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-white/10"><Check size={12} /></span>{t}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

// Google, or a 6-digit code by email. Sign up and sign in are the same flow; the mode sets the words
// and whether a new email may create an account.
export default function LoginPage() {
  const { session } = useAuth();
  const [mode, setMode] = useState("signin"); // signin | signup
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [sentTo, setSentTo] = useState("");
  const [wait, setWait] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(null); // google | send | verify

  useEffect(() => {
    if (wait <= 0) return undefined;
    const t = setTimeout(() => setWait(wait - 1), 1000);
    return () => clearTimeout(t);
  }, [wait]);

  if (session) return <Navigate to="/" replace />;

  const run = async (what, fn) => {
    setError("");
    setBusy(what);
    const { error: err } = await fn();
    setBusy(null);
    if (err) setError(explain(err, mode));
    return !err;
  };
  const google = () => run("google", () =>
    supabase.auth.signInWithOAuth({ provider: "google", options: { redirectTo: window.location.origin } }));
  const send = async (e) => {
    e?.preventDefault();
    const ok = await run("send", () =>
      supabase.auth.signInWithOtp({ email: email.trim(), options: { shouldCreateUser: mode === "signup" } }));
    if (ok) { setSentTo(email.trim()); setCode(""); setWait(RESEND_AFTER); }
  };
  const verify = (token = code) => token.length === 6 && run("verify", () =>
    supabase.auth.verifyOtp({ email: sentTo, token, type: "email" }));

  const signup = mode === "signup";

  return (
    <div className="grid min-h-screen grid-cols-1 bg-canvas p-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] lg:gap-3">
      <main className="flex min-w-0 flex-col rounded-[2rem] bg-surface px-6 py-8 sm:px-12">
        <Logo className="text-slate-900" />
        <div className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center py-10">
          {!sentTo ? (
            <div key={mode} className="animate-fade-up">
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{signup ? "Create your account" : "Welcome back"}</h1>
              <p className="mt-1 text-sm text-slate-500">
                {signup ? "Free to start. No password to remember." : "Sign in to your resumes and applications."}
              </p>
              <div className="mt-6"><Segmented value={mode} onChange={(m) => { setMode(m); setError(""); }}
                options={[["signin", "Sign in"], ["signup", "Sign up"]]} /></div>

              <button onClick={google} disabled={!!busy}
                className="mt-6 flex h-11 w-full items-center justify-center gap-2.5 rounded-xl border border-slate-300 bg-surface text-sm font-medium text-slate-800 shadow-sm transition hover:border-slate-400 hover:bg-slate-50 disabled:opacity-60">
                {busy === "google" ? <Loader2 size={18} className="animate-spin" /> : <GoogleIcon />}
                {signup ? "Sign up with Google" : "Continue with Google"}
              </button>

              <div className="my-5 flex items-center gap-3 text-xs text-slate-400">
                <span className="h-px flex-1 bg-slate-200" /> or with email <span className="h-px flex-1 bg-slate-200" />
              </div>

              <form onSubmit={send}>
                <label htmlFor="email" className="text-xs font-medium text-slate-600">Email address</label>
                <div className="relative mt-1">
                  <Mail size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                  <input id="email" type="email" required autoComplete="email" placeholder="you@college.edu" value={email}
                    onChange={(e) => setEmail(e.target.value)} className={`${field} h-11 rounded-xl pl-9`} />
                </div>
                <button disabled={!!busy || !email.trim()} className={`${btn.primary} mt-3 h-11 w-full rounded-xl text-sm`}>
                  {busy === "send" ? <Loader2 size={16} className="animate-spin" /> : <>Email me a code <ArrowRight size={15} /></>}
                </button>
              </form>
              <p className="mt-4 text-center text-[13px] text-slate-500">
                {signup ? "Already have an account? " : "New to Hireloop? "}
                <button onClick={() => { setMode(signup ? "signin" : "signup"); setError(""); }} className="font-medium text-slate-900 hover:underline">
                  {signup ? "Sign in" : "Create an account"}
                </button>
              </p>
            </div>
          ) : (
            <div className="animate-fade-up">
              <button onClick={() => { setSentTo(""); setError(""); }} className="mb-6 inline-flex items-center gap-1 text-[13px] text-slate-500 hover:text-slate-900">
                <ArrowLeft size={14} /> Use a different email
              </button>
              <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-fuchsia-500/15 to-indigo-500/15 text-violet-600 dark:text-violet-300">
                <Mail size={20} />
              </span>
              <h1 className="mt-4 text-2xl font-semibold tracking-tight text-slate-900">Check your email</h1>
              <p className="mt-1 text-sm text-slate-500">
                We sent a 6-digit code to <span className="font-medium text-slate-800">{sentTo}</span>. It works for one hour.
              </p>
              <form className="mt-6" onSubmit={(e) => { e.preventDefault(); verify(); }}>
                <CodeInput value={code} onChange={setCode} onDone={verify} disabled={busy === "verify"} />
                <button disabled={!!busy || code.length < 6} className={`${btn.primary} mt-4 h-11 w-full rounded-xl text-sm`}>
                  {busy === "verify" ? <Loader2 size={16} className="animate-spin" /> : signup ? "Create my account" : "Sign in"}
                </button>
              </form>
              <p className="mt-4 text-center text-[13px] text-slate-500">
                Didn't get it? Check spam, or{" "}
                {wait > 0 ? <span className="tabular-nums">send again in {wait}s</span>
                  : <button onClick={send} disabled={!!busy} className="font-medium text-slate-900 hover:underline">send a new code</button>}
              </p>
            </div>
          )}
          {error && <p role="alert" className="mt-4 animate-fade-in rounded-xl bg-red-50 px-3 py-2 text-[13px] text-red-700">{error}</p>}
        </div>
        <p className="flex items-center justify-center gap-1.5 text-xs text-slate-400">
          <ShieldCheck size={13} /> We never post anything or share your resume.
        </p>
      </main>
      <Showcase />
    </div>
  );
}
