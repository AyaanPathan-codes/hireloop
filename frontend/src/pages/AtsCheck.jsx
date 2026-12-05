import { useMutation } from "@tanstack/react-query";
import { Briefcase, Gauge, RotateCcw, ShieldCheck, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { checkAts } from "../api/ats.js";
import { AtsReport } from "../components/AtsMeter.jsx";
import { Composer, FileChip, Page, ToolButton, btn } from "../components/ui.jsx";

const STEPS = ["Reading your resume", "Finding the sections", "Checking every bullet", "Looking for numbers and verbs"];
const JOB_STEPS = ["Reading the job description", "Pulling out its skills", ...STEPS.slice(1), "Matching the job's keywords"];

// While it checks: a page with a scan line running over it and the current step.
function Scanning({ withJob }) {
  const steps = withJob ? JOB_STEPS : STEPS;
  const [i, setI] = useState(0);
  useEffect(() => { const t = setInterval(() => setI((x) => Math.min(x + 1, steps.length - 1)), 900); return () => clearInterval(t); }, [steps.length]);
  return (
    <div className="flex animate-fade-in flex-col items-center py-10">
      <div className="relative h-44 w-36 overflow-hidden rounded-xl border border-slate-200 bg-surface p-4 shadow-lg shadow-violet-500/10">
        {[70, 45, 0, 90, 80, 85, 0, 60, 88, 75].map((w, k) => (
          <div key={k} className={`mb-2 h-1.5 rounded-full ${w ? "bg-slate-200" : "bg-transparent"}`} style={{ width: `${w}%` }} />
        ))}
        <div className="absolute inset-x-0 h-10 animate-scan bg-gradient-to-b from-transparent via-fuchsia-500/25 to-transparent">
          <div className="absolute inset-x-0 top-1/2 h-px bg-fuchsia-500/70" />
        </div>
      </div>
      <p key={i} className="mt-5 animate-fade-up text-sm font-medium text-slate-800">{steps[i]}…</p>
      <div className="mt-3 flex gap-1.5">
        {steps.map((s, k) => <span key={s} className={`h-1.5 rounded-full transition-all ${k <= i ? "w-5 bg-violet-500" : "w-1.5 bg-slate-200"}`} />)}
      </div>
    </div>
  );
}

// Check any resume: paste it or attach the file, add a job description if you like. Nothing is saved.
export default function AtsCheck() {
  const location = useLocation();
  const [file, setFile] = useState(location.state?.file ?? null); // dropped on Home
  const [text, setText] = useState("");
  const [jd, setJd] = useState("");
  const [jdOpen, setJdOpen] = useState(false);
  const check = useMutation({ mutationFn: () => checkAts({ file, text: file ? "" : text, jobDescription: jdOpen ? jd : "" }) });
  useEffect(() => {  // a file dropped on Home: check it straight away
    if (location.state?.file) check.mutate();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const resumeOk = file || text.trim().length >= 100;
  const jdOk = !jdOpen || !jd.trim() || jd.trim().length >= 50;
  const canRun = resumeOk && jdOk;
  const r = check.data;
  const run = () => canRun && check.mutate();
  const reset = () => { check.reset(); };

  return (
    <Page icon={Gauge} title="ATS check" width="max-w-5xl"
      subtitle="See how an applicant tracking system reads your resume, and exactly what to fix. Nothing you add here is saved."
      actions={r && <button onClick={reset} className={btn.outline}><RotateCcw size={14} /> Check another</button>}>

      {!r && !check.isPending && (
        <div className="mx-auto max-w-2xl pt-4">
          <div className="text-center">
            <h2 className="bg-gradient-to-r from-fuchsia-500 via-violet-500 to-indigo-500 bg-clip-text text-2xl font-semibold tracking-tight text-transparent">
              How does an ATS see your resume?
            </h2>
            <p className="mt-1 text-[13px] text-slate-500">Attach it or paste it. Add the job description for the full, keyword-matched score.</p>
          </div>
          <div className="mt-6">
            <Composer
              value={file ? undefined : text} onChange={file ? undefined : setText} rows={6} maxLength={30000}
              placeholder="Paste your whole resume here, or attach the PDF or DOCX"
              files={file ? [{ name: file.name, note: "Ready to check", onRemove: () => setFile(null) }] : []}
              onFile={setFile}
              tools={
                <ToolButton active={jdOpen} onClick={() => setJdOpen(!jdOpen)} title="Add a job description">
                  <Briefcase size={16} strokeWidth={1.75} /> <span className="hidden sm:inline">Job description</span>
                </ToolButton>
              }
              hint={!resumeOk && text.trim() ? "Paste the whole resume" : "Nothing is saved"}
              onSubmit={run} canSubmit={canRun} pending={check.isPending} submitLabel="Check my resume">
              {file && (
                <p className="px-4 pt-4 text-sm text-slate-500">
                  <span className="font-medium text-slate-700">{file.name}</span> is attached.
                  {!jdOpen && " Add a job description to check it against a job, or press the arrow."}
                </p>
              )}
              {jdOpen && (
                <div className="mx-3 mt-3 animate-fade-up rounded-xl border border-slate-200 bg-slate-50">
                  <p className="flex items-center gap-1.5 px-3 pt-2.5 text-xs font-medium text-slate-500">
                    <Briefcase size={12} /> Job description
                  </p>
                  <textarea value={jd} onChange={(e) => setJd(e.target.value)} rows={5} maxLength={20000} autoFocus
                    placeholder="Paste the job description: we'll check which of its keywords your resume has"
                    aria-label="Job description"
                    className="block w-full resize-none bg-transparent px-3 pb-3 pt-1 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none" />
                </div>
              )}
            </Composer>
            {!jdOk && <p className="mt-2 text-center text-xs text-amber-700">Paste the whole job description (50+ characters).</p>}
            {check.isError && <p className="mt-2 text-center text-sm text-red-600">{check.error.message}</p>}
          </div>

          <div className="mt-8 grid gap-3 sm:grid-cols-3">
            {[
              [ShieldCheck, "9 real checks", "Keywords, headings, contact, numbers, verbs, bullet length and more."],
              [Sparkles, "Fixes, not just a number", "Every lost point says why it matters and which lines to change."],
              [Briefcase, "Job keywords", "Add a job and see which of its skills are missing or misspelt."],
            ].map(([Icon, t, d], i) => (
              <div key={t} className="animate-fade-up rounded-xl border border-slate-200 p-3.5" style={{ animationDelay: `${120 + i * 60}ms` }}>
                <Icon size={16} className="text-violet-500" />
                <p className="mt-2 text-[13px] font-medium text-slate-800">{t}</p>
                <p className="mt-0.5 text-xs text-slate-500">{d}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {check.isPending && <Scanning withJob={jdOpen && jd.trim().length >= 50} />}

      {r && (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-2">
            {file ? <FileChip name={file.name} note="Checked" /> : <FileChip name="Pasted resume.txt" note="Checked" />}
            {r.with_job && <FileChip name={`${r.job_title || "Job description"}.job`} note="Compared with this job" />}
          </div>
          <AtsReport ats={r} withJob={r.with_job} jobTitle={r.job_title} />
          <div className="relative overflow-hidden rounded-2xl border border-slate-200 bg-surface p-5">
            <div aria-hidden="true" className="pointer-events-none absolute -right-10 -top-10 h-40 w-40 rounded-full bg-fuchsia-500/15 blur-3xl" />
            <div className="relative flex flex-wrap items-center gap-4">
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-slate-900">Let GetTailrd fix it for you</p>
                <p className="text-[13px] text-slate-500">
                  {r.with_job ? "Get a resume in this job's words, with stronger bullets. Nothing you haven't done is added."
                    : "Get a clean, ATS-friendly resume with stronger bullets. Nothing you haven't done is added."}
                </p>
              </div>
              <Link to="/ats-resume" state={{ jd: r.with_job ? jd : "" }} className={btn.ai}>
                <Sparkles size={14} /> {r.with_job ? "Tailor for this job" : "Make an ATS resume"}
              </Link>
            </div>
          </div>
        </div>
      )}
    </Page>
  );
}
