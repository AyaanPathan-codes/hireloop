import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { checkAts } from "../api/ats.js";
import { AtsChecks, AtsRing } from "../components/AtsMeter.jsx";

// Check any resume: paste text or upload a file, with an optional job description. Nothing is saved.
export default function AtsCheck() {
  const [mode, setMode] = useState("upload"); // upload | paste
  const location = useLocation();
  const [file, setFile] = useState(location.state?.file ?? null); // dropped on Home
  const [text, setText] = useState("");
  const [jd, setJd] = useState("");
  const fileInput = useRef(null);
  const check = useMutation({
    mutationFn: () => checkAts({ file: mode === "upload" ? file : null, text: mode === "paste" ? text : "", jobDescription: jd }),
  });
  useEffect(() => {  // a file dropped on Home: check it straight away
    if (location.state?.file) check.mutate();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const r = check.data;
  const canRun = (mode === "upload" ? !!file : text.trim().length >= 100) && !check.isPending;
  const seg = (on) => `rounded px-3 py-1 ${on ? "bg-ink text-on-ink" : "text-slate-600 hover:text-slate-900"}`;
  const area = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none";

  return (
    <main className="mx-auto max-w-4xl px-4 py-8">
      <h1 className="text-2xl font-medium text-slate-900">ATS check</h1>
      <p className="mt-1 text-sm text-slate-500">
        See how an applicant tracking system reads any resume. Add a job description to check it against that job.
        Nothing you add here is saved.
      </p>

      <div className="mt-6 grid gap-6 md:grid-cols-2">
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); if (canRun) check.mutate(); }}>
          <div>
            <p className="text-sm font-medium text-slate-700">Your resume</p>
            <div className="mt-1 inline-flex rounded-md border border-slate-300 p-0.5 text-sm" role="group">
              <button type="button" onClick={() => setMode("upload")} className={seg(mode === "upload")}>Upload</button>
              <button type="button" onClick={() => setMode("paste")} className={seg(mode === "paste")}>Paste text</button>
            </div>
            {mode === "upload" ? (
              <>
                <input ref={fileInput} type="file" accept=".pdf,.docx" className="hidden"
                  onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
                <button type="button" onClick={() => fileInput.current?.click()}
                  className="mt-2 w-full truncate rounded-md border border-dashed border-slate-300 px-3 py-6 text-center text-sm text-slate-600 hover:border-indigo-400">
                  {file ? file.name : "Choose a PDF or DOCX (max 5 MB)"}
                </button>
              </>
            ) : (
              <textarea rows={10} maxLength={30000} value={text} onChange={(e) => setText(e.target.value)}
                placeholder="Paste your whole resume" className={`mt-2 ${area}`} />
            )}
          </div>
          <div>
            <p className="text-sm font-medium text-slate-700">Job description <span className="font-normal text-slate-400">(optional)</span></p>
            <textarea rows={8} maxLength={20000} value={jd} onChange={(e) => setJd(e.target.value)}
              placeholder="Paste the job description to see which of its keywords your resume has" className={`mt-1 ${area}`} />
          </div>
          <button disabled={!canRun}
            className="w-full rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50">
            {check.isPending ? (jd.trim() ? "Reading the job and checking..." : "Checking...") : "Check my resume"}
          </button>
          {check.isError && <p className="text-sm text-red-600">{check.error.message}</p>}
        </form>

        <section>
          {!r && !check.isPending && (
            <div className="flex h-full min-h-48 items-center justify-center rounded-xl border border-dashed border-slate-300 p-6 text-center text-sm text-slate-400">
              Your score and what to fix will show here.
            </div>
          )}
          {r && (
            <div className="rounded-xl border border-slate-200 p-5">
              <div className="flex items-center gap-4">
                <AtsRing score={r.score} size={88} />
                <div>
                  <h2 className="font-medium text-slate-900">
                    {r.with_job ? `ATS score for ${r.job_title || "this job"}` : "General ATS score"}
                  </h2>
                  <p className="text-sm text-slate-500">
                    {r.score >= 75 ? "Strong. Most ATS will read this well." : r.score >= 50 ? "Okay. A few fixes will help." : "Needs work. Start with the fixes below."}
                  </p>
                </div>
              </div>
              {r.with_job && (
                <div className="mt-4 space-y-2 text-sm">
                  {r.matched.length > 0 && (
                    <p><span className="font-medium text-emerald-700">Found:</span> <span className="text-slate-600">{r.matched.join(", ")}</span></p>
                  )}
                  {r.missing.length > 0 && (
                    <p><span className="font-medium text-amber-700">Missing:</span> <span className="text-slate-600">{r.missing.join(", ")}</span></p>
                  )}
                  {r.reworded.length > 0 && (
                    <p><span className="font-medium text-slate-700">Write as the job does:</span> <span className="text-slate-600">{r.reworded.join(", ")}</span></p>
                  )}
                  <p className="text-xs text-slate-400">Only add missing skills you have really used.</p>
                </div>
              )}
              <div className="mt-4 border-t border-slate-100 pt-3"><AtsChecks ats={r} open /></div>
              <Link to="/ats-resume" state={{ jd: r.with_job ? jd : "" }}
                className="mt-4 block rounded-md bg-indigo-600 px-4 py-2 text-center text-sm font-medium text-white hover:bg-indigo-700">
                {r.with_job ? "Make an ATS-friendly resume for this job →" : "Make an ATS-friendly resume →"}
              </Link>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
