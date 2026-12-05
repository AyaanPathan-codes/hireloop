import { useState } from "react";
import { Navigate } from "react-router-dom";
import { supabase } from "./supabase.js";
import { useAuth } from "./AuthProvider.jsx";

const inputClass = "w-full rounded-lg border border-slate-300 bg-surface px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 transition focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20";
const primaryButton = "w-full rounded-lg bg-ink px-3 py-2.5 text-sm font-medium text-on-ink transition hover:bg-ink/90 disabled:opacity-50";

// Google login + email OTP (6-digit code), per CLAUDE.md section 2.
export default function LoginPage() {
  const { session } = useAuth();
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [codeSent, setCodeSent] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (session) return <Navigate to="/" replace />;

  const run = async (fn) => {
    setError("");
    setBusy(true);
    const { error: err } = await fn();
    setBusy(false);
    if (err) setError(err.message);
    return !err;
  };

  const google = () =>
    run(() =>
      supabase.auth.signInWithOAuth({
        provider: "google",
        options: { redirectTo: window.location.origin },
      })
    );

  const sendCode = async (e) => {
    e.preventDefault();
    if (await run(() => supabase.auth.signInWithOtp({ email, options: { shouldCreateUser: true } })))
      setCodeSent(true);
  };

  const verifyCode = (e) => {
    e.preventDefault();
    run(() => supabase.auth.verifyOtp({ email, token: code.trim(), type: "email" }));
  };

  return (
    <main className="mx-auto mt-8 max-w-sm px-4 font-sans text-slate-800">
      <h1 className="text-2xl font-medium text-slate-900">Log in to Hireloop</h1>
      <button
        onClick={google}
        disabled={busy}
        className="mt-4 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
      >
        Continue with Google
      </button>
      <p className="my-4 text-center text-sm text-slate-400">or</p>
      {!codeSent ? (
        <form onSubmit={sendCode}>
          <input type="email" required placeholder="you@college.edu" value={email}
            onChange={(e) => setEmail(e.target.value)} className={inputClass} />
          <button disabled={busy} className={`${primaryButton} mt-2`}>
            Email me a code
          </button>
        </form>
      ) : (
        <form onSubmit={verifyCode}>
          <p className="text-sm text-slate-600">We sent a code to {email}.</p>
          <input inputMode="numeric" required placeholder="6-digit code" value={code}
            onChange={(e) => setCode(e.target.value)} className={`${inputClass} mt-2`} />
          <button disabled={busy} className={`${primaryButton} mt-2`}>
            Verify and log in
          </button>
          <button type="button" onClick={() => setCodeSent(false)}
            className="mt-2 text-sm text-slate-500 hover:text-slate-700">
            Use a different email
          </button>
        </form>
      )}
      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
    </main>
  );
}
