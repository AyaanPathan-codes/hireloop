import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { listJobs } from "../api/jobs.js";
import { FitBadge, LevelBadge } from "../components/JobBadges.jsx";

const LEVELS = [["", "All levels"], ["fresher", "Fresher"], ["junior", "Junior"], ["mid", "Mid"], ["senior", "Senior"]];
const input = "rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none";

export default function Jobs() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const location = params.get("location") ?? "";
  const level = params.get("level") ?? "";
  const page = Number(params.get("page") ?? 1);
  const [draft, setDraft] = useState({ q, location });
  useEffect(() => setDraft({ q, location }), [q, location]);

  const update = (patch) => {
    const next = { q, location, level, ...patch, page: patch.page ?? 1 };
    setParams(Object.fromEntries(Object.entries(next).filter(([, v]) => v !== "" && v !== 1)));
  };

  const jobs = useQuery({
    queryKey: ["jobs", q, location, level, page],
    queryFn: () => listJobs({ q, location, level, page }),
    placeholderData: (prev) => prev,
    // keep polling while any listed job is still being analysed
    refetchInterval: (query) =>
      query.state.data?.items.some((j) => j.analysis_status === "pending" || j.fit?.matching === "checking") ? 2500 : false,
  });

  return (
    <main className="mx-auto max-w-4xl px-4 py-8">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-medium text-slate-900">Jobs</h1>
          <p className="mt-1 text-sm text-slate-500">See how well you match, and whether a job is fresher-friendly.</p>
        </div>
        <Link to="/jobs/new" className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700">
          + Add a job
        </Link>
      </div>

      <form className="mt-6 flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); update(draft); }}>
        <input className={`${input} min-w-[14rem] flex-1`} placeholder="Search title, company or skills"
          value={draft.q} onChange={(e) => setDraft({ ...draft, q: e.target.value })} />
        <input className={`${input} w-40`} placeholder="City"
          value={draft.location} onChange={(e) => setDraft({ ...draft, location: e.target.value })} />
        <button className="rounded-md border border-slate-300 px-4 py-2 text-sm hover:bg-slate-50">Search</button>
      </form>
      <div className="mt-3 flex flex-wrap gap-2">
        {LEVELS.map(([value, label]) => (
          <button key={value} onClick={() => update({ level: value })}
            className={`rounded-full px-3 py-1 text-sm ${level === value ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"}`}>
            {label}
          </button>
        ))}
      </div>

      <div className="mt-6 space-y-3">
        {jobs.isLoading && <p className="text-sm text-slate-500">Loading jobs...</p>}
        {jobs.isError && <p className="text-sm text-red-600">{jobs.error.message}</p>}
        {jobs.data?.items.length === 0 && (
          <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">
            {q || location || level ? "No jobs match these filters." : "No jobs yet. Add a job link or paste a description to see how well you match."}
          </div>
        )}
        {jobs.data?.items.map((j) => <JobCard key={j.id} job={j} />)}
      </div>

      {jobs.data && (page > 1 || jobs.data.has_more) && (
        <div className="mt-6 flex justify-between text-sm">
          <button disabled={page <= 1} onClick={() => update({ page: page - 1 })} className="text-indigo-600 disabled:text-slate-300">← Previous</button>
          <button disabled={!jobs.data.has_more} onClick={() => update({ page: page + 1 })} className="text-indigo-600 disabled:text-slate-300">Next →</button>
        </div>
      )}
    </main>
  );
}

function JobCard({ job }) {
  return (
    <Link to={`/jobs/${job.id}`} className="block rounded-xl border border-slate-200 p-4 transition hover:border-indigo-300 hover:shadow-sm">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <p className={`truncate font-medium ${job.title ? "text-slate-900" : "text-slate-400"}`}>
            {job.title || (job.analysis_status === "pending" ? "Reading job..." : "Untitled job")}
          </p>
          <p className="truncate text-sm text-slate-500">{[job.company, job.location].filter(Boolean).join(" · ") || "Company not stated"}</p>
        </div>
        <FitBadge fit={job.fit} status={job.analysis_status} />
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <LevelBadge level={job.experience_label} min={job.experience_min_years} max={job.experience_max_years} />
        {job.source === "manual" && <span className="text-xs text-slate-400">Pasted by you</span>}
        {job.fit_warning && <span className="text-xs text-amber-700">⚠ {job.fit_warning}</span>}
      </div>
    </Link>
  );
}
