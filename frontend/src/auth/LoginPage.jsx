import { useState } from "react";
import { Navigate } from "react-router-dom";
import { supabase } from "./supabase.js";
import { useAuth } from "./AuthProvider.jsx";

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
    <main style={{ fontFamily: "system-ui, sans-serif", padding: "2rem", maxWidth: 360 }}>
      <h1 style={{ fontSize: 24, fontWeight: 500 }}>Log in to Hireloop</h1>
      <button onClick={google} disabled={busy} style={{ width: "100%", padding: 10 }}>
        Continue with Google
      </button>
      <p style={{ textAlign: "center", color: "#888" }}>or</p>
      {!codeSent ? (
        <form onSubmit={sendCode}>
          <input type="email" required placeholder="you@college.edu" value={email}
            onChange={(e) => setEmail(e.target.value)} style={{ width: "100%", padding: 8 }} />
          <button disabled={busy} style={{ width: "100%", padding: 10, marginTop: 8 }}>
            Email me a code
          </button>
        </form>
      ) : (
        <form onSubmit={verifyCode}>
          <p>We sent a code to {email}.</p>
          <input inputMode="numeric" required placeholder="6-digit code" value={code}
            onChange={(e) => setCode(e.target.value)} style={{ width: "100%", padding: 8 }} />
          <button disabled={busy} style={{ width: "100%", padding: 10, marginTop: 8 }}>
            Verify and log in
          </button>
          <button type="button" onClick={() => setCodeSent(false)}
            style={{ marginTop: 8, background: "none", border: "none", color: "#555" }}>
            Use a different email
          </button>
        </form>
      )}
      {error && <p style={{ color: "crimson" }}>{error}</p>}
    </main>
  );
}
