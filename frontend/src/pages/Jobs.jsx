import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { listJobs } from "../api/jobs.js";
import { FitBadge, LevelBadge } from "../components/JobBadges.jsx";

const CITIES = [["", "All cities"], ["bengaluru", "Bengaluru"], ["hyderabad", "Hyderabad"], ["pune", "Pune"],
  ["delhi-ncr", "Delhi NCR"], ["mumbai", "Mumbai"], ["chennai", "Chennai"], ["kolkata", "Kolkata"],
  ["ahmedabad", "Ahmedabad"], ["kochi", "Kochi / Trivandrum"], ["jaipur", "Jaipur"], ["chandigarh", "Chandigarh"],
  ["coimbatore", "Coimbatore"], ["remote", "Remote"]];
const POSTED = [["", "Any time"], ["1", "Last 24 hours"], ["3", "Last 3 days"], ["7", "Last 7 days"], ["30", "Last 30 days"]];
const SOURCES = [["", "All jobs"], ["mine", "Added by me"]];
const SOURCE_NAMES = { greenhouse: "company careers page", lever: "company careers page", ashby: "company careers page", smartrecruiters: "company careers page", workday: "company careers page", adzuna: "Adzuna" };

function ago(iso) {
  if (!iso) return null;
  const days = Math.floor((Date.now() - new Date(iso).getTime()) / 86400000);
  if (days < 1) return "Posted today";
  if (days === 1) return "Posted yesterday";
  if (days < 30) return `Posted ${days} days ago`;
  const months = Math.floor(days / 30);
  return `Posted ${months} month${months > 1 ? "s" : ""} ago`;
}

const PAGE_SIZE = 20; // same as the backend (services/jobs.py)
const LEVELS = [["", "All levels"], ["fresher", "Fresher"], ["junior", "Junior"], ["mid", "Mid"], ["senior", "Senior"]];
const input = "rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none";

export default function Jobs() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const location = params.get("location") ?? "";
  const level = params.get("level") ?? "";
  const source = params.get("source") ?? "";
  const internship = params.get("internship") === "true";
  const city = params.get("city") ?? "";
  const posted = params.get("posted_within") ?? "";
  const page = Number(params.get("page") ?? 1);
  const [draft, setDraft] = useState({ q, location });
  useEffect(() => setDraft({ q, location }), [q, location]);

  const update = (patch) => {
    const next = { q, location, level, source, city, posted_within: posted, internship: internship ? "true" : "",
      ...patch, page: patch.page ?? 1 };
    setParams(Object.fromEntries(Object.entries(next).filter(([, v]) => v !== "" && v !== 1)));
  };

  const jobs = useQuery({
    queryKey: ["jobs", q, location, level, source, internship, city, posted, page],
    queryFn: () => listJobs({ q, location, level, source, internship: internship || "", city, posted_within: posted, page }),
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
        <select className={`${input} w-44 bg-white`} value={city} onChange={(e) => update({ city: e.target.value })}
          aria-label="City">
          {CITIES.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
        </select>
        <select className={`${input} w-40 bg-white`} value={posted} onChange={(e) => update({ posted_within: e.target.value })}
          aria-label="Posted">
          {POSTED.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
        </select>
        <button className="rounded-md border border-slate-300 px-4 py-2 text-sm hover:bg-slate-50">Search</button>
      </form>
      <div className="mt-5 flex gap-6 border-b border-slate-200 text-sm">
        {SOURCES.map(([value, label]) => (
          <button key={value} onClick={() => update({ source: value })}
            className={`-mb-px border-b-2 pb-2 ${source === value ? "border-indigo-600 font-medium text-slate-900" : "border-transparent text-slate-500 hover:text-slate-800"}`}>
            {label}
          </button>
        ))}
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {LEVELS.map(([value, label]) => (
          <button key={value} onClick={() => update({ level: value })}
            className={`rounded-full px-3 py-1 text-sm ${level === value ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"}`}>
            {label}
          </button>
        ))}
        <span className="mx-1 w-px bg-slate-200" />
        <button onClick={() => update({ internship: internship ? "" : "true" })}
          className={`rounded-full px-3 py-1 text-sm ${internship ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"}`}>
          Internships
        </button>
      </div>

      {jobs.data && jobs.data.total > 0 && (
        <p className="mt-6 text-sm text-slate-500">
          <span className="font-medium text-slate-900">{jobs.data.total.toLocaleString("en-IN")}</span>{" "}
          {jobs.data.total === 1 ? "job" : "jobs"}
          {jobs.data.pages > 1 && <> · showing {(page - 1) * PAGE_SIZE + 1}–{(page - 1) * PAGE_SIZE + jobs.data.items.length}</>}
        </p>
      )}
      <div className="mt-3 space-y-3">
        {jobs.isLoading && <p className="text-sm text-slate-500">Loading jobs...</p>}
        {jobs.isError && <p className="text-sm text-red-600">{jobs.error.message}</p>}
        {jobs.data?.items.length === 0 && (
          <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">
            {q || location || level || city || posted || internship ? "No jobs match these filters." : "No jobs yet. Add a job link or paste a description to see how well you match."}
          </div>
        )}
        {jobs.data?.items.map((j) => <JobCard key={j.id} job={j} />)}
      </div>

      {jobs.data && jobs.data.pages > 1 && (
        <div className="mt-6 flex items-center justify-between text-sm">
          <button disabled={page <= 1} onClick={() => update({ page: page - 1 })} className="text-indigo-600 disabled:text-slate-300">← Previous</button>
          <span className="text-slate-500">
            Page <span className="font-medium tabular-nums text-slate-900">{page}</span> of{" "}
            <span className="tabular-nums">{jobs.data.pages}</span>
          </span>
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
        <span className="text-xs text-slate-400">
          {[job.source === "manual" ? "Added by you" : SOURCE_NAMES[job.source] && `From ${SOURCE_NAMES[job.source]}`,
            job.source !== "manual" && ago(job.posted_at)].filter(Boolean).join(" · ")}
        </span>
        {job.fit_warning && <span className="text-xs text-amber-700">⚠ {job.fit_warning}</span>}
      </div>
    </Link>
  );
}
