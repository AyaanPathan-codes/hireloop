import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { jobFromUrl, pasteJob } from "../api/jobs.js";

const input = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none";
const primary = "rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50";
const MAX = 20000;
const isUrl = (s) => /^https?:\/\/\S+\.\S+/i.test(s.trim());

export default function JobNew() {
  const [mode, setMode] = useState("link");
  const [url, setUrl] = useState("");
  const [notice, setNotice] = useState(null); // why we switched to the text form
  const [form, setForm] = useState({ description: "", title: "", company: "", location: "", source_url: "" });
  const navigate = useNavigate();
  const qc = useQueryClient();
  const done = (job) => { qc.invalidateQueries({ queryKey: ["jobs"] }); navigate(`/jobs/${job.id}`); };

  const fromLink = useMutation({
    mutationFn: () => jobFromUrl(url.trim()),
    onSuccess: done,
    onError: (err) => {
      if (["NEEDS_PASTE", "FETCH_FAILED"].includes(err.code)) {
        setForm((f) => ({ ...f, source_url: url.trim() }));
        setNotice(err.message);
        setMode("text");
      }
    },
  });
  const fromText = useMutation({
    mutationFn: () => pasteJob(Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v.trim() || null]))),
    onSuccess: done,
  });
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const textErrors = fromText.error?.status === 422 ? fromText.error.details?.errors ?? [] : [];

  return (
    <main className="mx-auto max-w-3xl px-4 py-8">
      <Link to="/jobs" className="text-sm text-slate-500 hover:text-slate-800">← Jobs</Link>
      <h1 className="mt-2 text-2xl font-medium text-slate-900">Add a job</h1>
      <p className="mt-1 text-sm text-slate-500">We read the job, pick out the skills it asks for and show how well you match. Only you can see jobs you add.</p>

      <div className="mt-6 inline-flex rounded-lg bg-slate-100 p-1 text-sm">
        {[["link", "Paste a link"], ["text", "Paste the text"]].map(([m, label]) => (
          <button key={m} type="button" onClick={() => { setMode(m); setNotice(null); }}
            className={`rounded-md px-4 py-1.5 ${mode === m ? "bg-white font-medium text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"}`}>
            {label}
          </button>
        ))}
      </div>

      {mode === "link" ? (
        <form className="mt-5 space-y-3" onSubmit={(e) => { e.preventDefault(); fromLink.mutate(); }}>
          <input className={input} type="url" autoFocus placeholder="https://jobs.lever.co/company/..." value={url}
            onChange={(e) => setUrl(e.target.value)} />
          <p className="text-xs text-slate-500">
            Works best with company career pages and Greenhouse, Lever or Ashby links. For LinkedIn, Naukri or Indeed,
            copy the description and use “Paste the text”.
          </p>
          {fromLink.isError && !["NEEDS_PASTE", "FETCH_FAILED"].includes(fromLink.error.code) && (
            <p className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">{fromLink.error.message}</p>
          )}
          <button disabled={!isUrl(url) || fromLink.isPending} className={primary}>
            {fromLink.isPending ? "Reading the job page..." : "Check my match"}
          </button>
        </form>
      ) : (
        <form className="mt-5 space-y-4" onSubmit={(e) => { e.preventDefault(); fromText.mutate(); }}>
          {notice && <p className="rounded-md bg-amber-50 p-3 text-sm text-amber-800">{notice}</p>}
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">Job description</span>
            <textarea rows={14} className={input} value={form.description} onChange={set("description")} maxLength={MAX}
              autoFocus={!!notice} placeholder="Paste the whole job post here..." />
            <span className="mt-1 block text-right text-xs text-slate-400">{form.description.length.toLocaleString()} / {MAX.toLocaleString()}</span>
          </label>
          <details className="rounded-lg border border-slate-200 p-4 text-sm" open={!!form.source_url}>
            <summary className="cursor-pointer text-slate-600">Optional: title, company, city, link (we usually find these)</summary>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <input className={input} placeholder="Job title" value={form.title} onChange={set("title")} />
              <input className={input} placeholder="Company" value={form.company} onChange={set("company")} />
              <input className={input} placeholder="City" value={form.location} onChange={set("location")} />
              <input className={input} placeholder="Link to the post (https://...)" value={form.source_url} onChange={set("source_url")} />
            </div>
          </details>
          {fromText.isError && (
            <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              {textErrors.length ? textErrors.map((e, i) => <p key={i}>{e.loc}: {e.msg}</p>) : fromText.error.message}
            </div>
          )}
          <button disabled={form.description.trim().length < 50 || fromText.isPending} className={primary}>
            {fromText.isPending ? "Saving..." : "Check my match"}
          </button>
        </form>
      )}
    </main>
  );
}
