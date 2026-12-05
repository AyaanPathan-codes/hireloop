import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { getProfile } from "../api/profile.js";
import { getQuota, listSources, quickTailor } from "../api/tailor.js";

// Make an ATS-friendly resume in one step: for a pasted job description, or in general.
export default function AtsResume() {
  const location = useLocation();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [target, setTarget] = useState("job"); // job | general
  const [jd, setJd] = useState(location.state?.jd ?? "");
  const [title, setTitle] = useState("");
  const [company, setCompany] = useState("");
  const [source, setSource] = useState("profile"); // profile | new | "resume:<id>" | "upload:<id>"
  const [file, setFile] = useState(null);
  const [pages, setPages] = useState(null); // null: follow the recommendation
  const fileInput = useRef(null);

  const profile = useQuery({ queryKey: ["profile"], queryFn: getProfile });
  const saved = useQuery({ queryKey: ["tailor-sources"], queryFn: listSources });
  const quota = useQuery({ queryKey: ["tailor-quota"], queryFn: getQuota });

  const years = Number(profile.data?.years_experience ?? 0);
  const rec = years >= 2 ? 2 : 1;
  const chosen = pages ?? rec;

  const start = useMutation({
    mutationFn: () => quickTailor({
      jobDescription: target === "job" ? jd : "", jobTitle: title, company,
      source: source !== "profile" && source !== "new" ? source : null,
      file: source === "new" ? file : null, pages: chosen,
    }),
    onSuccess: (t) => {
      ["tailor-quota", "tailors", "tailor-sources", "jobs"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
      navigate(`/tailor/${t.id}`);
    },
  });

  const left = quota.data?.left;
  const jdOk = target === "general" || jd.trim().length >= 50;
  const canRun = jdOk && (source !== "new" || file) && left !== 0 && !start.isPending;
  const missing = start.error?.code === "PROFILE_INCOMPLETE" ? start.error.details?.missing ?? [] : [];
  const seg = (on) => `rounded px-3 py-1.5 ${on ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"}`;
  const field = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none";
  const step = "flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-indigo-600 text-xs font-medium text-white";

  return (
    <main className="mx-auto max-w-3xl px-4 py-8">
      <h1 className="text-2xl font-medium text-slate-900">ATS-friendly resume</h1>
      <p className="mt-1 text-sm text-slate-500">
        Paste any job description and get a resume in that job's words, or make a clean general one.
        One column, standard headings, plain text ATS can read. Nothing is added that you haven't done.
      </p>

      <form className="mt-6 space-y-6" onSubmit={(e) => { e.preventDefault(); if (canRun) start.mutate(); }}>
        <section className="rounded-xl border border-slate-200 p-5">
          <div className="flex items-center gap-2"><span className={step}>1</span><h2 className="font-medium text-slate-900">What is it for?</h2></div>
          <div className="mt-3 inline-flex rounded-md border border-slate-300 p-0.5 text-sm" role="group">
            <button type="button" onClick={() => setTarget("job")} className={seg(target === "job")}>A specific job</button>
            <button type="button" onClick={() => setTarget("general")} className={seg(target === "general")}>General (no job)</button>
          </div>
          {target === "job" ? (
            <div className="mt-3 space-y-2">
              <textarea rows={9} maxLength={20000} value={jd} onChange={(e) => setJd(e.target.value)}
                placeholder="Paste the full job description (from LinkedIn, Naukri, a careers page...)" className={field} />
              <div className="grid gap-2 sm:grid-cols-2">
                <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={300} placeholder="Job title (optional)" className={field} />
                <input value={company} onChange={(e) => setCompany(e.target.value)} maxLength={200} placeholder="Company (optional)" className={field} />
              </div>
              <p className="text-xs text-slate-500">
                We read the skills it asks for and use its exact words. The job is saved to your Jobs, so you can track it.
              </p>
            </div>
          ) : (
            <p className="mt-3 text-sm text-slate-600">
              A clean resume for the role in your headline
              {profile.data?.headline ? <> (<span className="font-medium">{profile.data.headline}</span>)</> : ""}:
              standard skill names, strong verbs, best bullets first. Good for applying broadly.
            </p>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 p-5">
          <div className="flex items-center gap-2"><span className={step}>2</span><h2 className="font-medium text-slate-900">Start from</h2></div>
          <select value={source} onChange={(e) => setSource(e.target.value)} aria-label="Resume to start from" className={`mt-3 ${field}`}>
            <option value="profile">My profile</option>
            {saved.data?.length > 0 && (
              <optgroup label="Your resumes">
                {saved.data.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} · {new Date(s.created_at).toLocaleDateString("en-IN", { day: "numeric", month: "short" })}
                  </option>
                ))}
              </optgroup>
            )}
            <option value="new">Upload a new resume...</option>
          </select>
          {source === "new" && (
            <>
              <input ref={fileInput} type="file" accept=".pdf,.docx" className="hidden" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
              <button type="button" onClick={() => fileInput.current?.click()}
                className="mt-2 w-full truncate rounded-md border border-dashed border-slate-300 px-3 py-4 text-center text-sm text-slate-600 hover:border-indigo-400">
                {file ? file.name : "Choose a PDF or DOCX (max 5 MB)"}
              </button>
            </>
          )}
          {source !== "profile" && <p className="mt-1 text-xs text-slate-500">Used for this resume only. Your profile isn't changed.</p>}
        </section>

        <section className="rounded-xl border border-slate-200 p-5">
          <div className="flex items-center gap-2"><span className={step}>3</span><h2 className="font-medium text-slate-900">Length</h2></div>
          <div className="mt-3 inline-flex rounded-md border border-slate-300 p-0.5 text-sm" role="group">
            {[1, 2].map((n) => (
              <button key={n} type="button" onClick={() => setPages(n)} className={seg(chosen === n)}>
                {n} page{n > 1 ? "s" : ""}{n === rec && <span className="ml-1 text-[10px] opacity-70">★</span>}
              </button>
            ))}
          </div>
          <p className="mt-1 text-xs text-slate-500">
            ★ {rec === 2 ? `2 pages: you have ${years}+ years of experience.` : "1 page: best for freshers and juniors."}
            {target === "job" && " For a mid or senior job, 2 pages is fine too."}
          </p>
        </section>

        <div>
          <button disabled={!canRun}
            className="w-full rounded-md bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50">
            {start.isPending ? "Starting..." : target === "job" ? "Make my resume for this job" : "Make my ATS-friendly resume"}
          </button>
          {quota.data && (
            <p className={`mt-1.5 text-center text-xs ${left === 0 ? "text-red-600" : "text-slate-500"}`}>
              {left === 0 ? `You've used all ${quota.data.limit} free resumes this month.` : `${left} of ${quota.data.limit} free this month`}
            </p>
          )}
          {target === "job" && jd.trim().length > 0 && jd.trim().length < 50 && (
            <p className="mt-1 text-center text-xs text-amber-700">Paste the whole job description.</p>
          )}
          {start.isError && !missing.length && <p className="mt-2 text-sm text-red-600">{start.error.message}</p>}
          {missing.length > 0 && (
            <div className="mt-2 rounded-md bg-amber-50 p-3 text-sm text-amber-900">
              <p className="font-medium">Add these to your profile first, or start from a resume file:</p>
              <ul className="mt-1 list-disc pl-5">{missing.map((m) => <li key={m.field + m.message}>{m.message}</li>)}</ul>
              <Link to="/profile" className="mt-1 inline-block font-medium text-indigo-700 hover:underline">Open profile →</Link>
            </div>
          )}
        </div>
      </form>
    </main>
  );
}
