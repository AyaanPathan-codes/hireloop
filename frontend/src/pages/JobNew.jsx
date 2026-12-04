import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { pasteJob } from "../api/jobs.js";

const input = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none";
const MAX = 20000;

export default function JobNew() {
  const [form, setForm] = useState({ description: "", title: "", company: "", location: "", source_url: "" });
  const navigate = useNavigate();
  const qc = useQueryClient();
  const paste = useMutation({
    mutationFn: () => pasteJob(Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v.trim() || null]))),
    onSuccess: (job) => { qc.invalidateQueries({ queryKey: ["jobs"] }); navigate(`/jobs/${job.id}`); },
  });
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const tooShort = form.description.trim().length < 50;
  const errors = paste.error?.status === 422 ? paste.error.details?.errors ?? [] : [];

  return (
    <main className="mx-auto max-w-3xl px-4 py-8">
      <Link to="/jobs" className="text-sm text-slate-500 hover:text-slate-800">← Jobs</Link>
      <h1 className="mt-2 text-2xl font-medium text-slate-900">Paste a job</h1>
      <p className="mt-1 text-sm text-slate-500">
        Copy the full job description from LinkedIn, Naukri or a company site. Only you can see jobs you paste.
      </p>

      <form className="mt-6 space-y-4" onSubmit={(e) => { e.preventDefault(); paste.mutate(); }}>
        <label className="block text-sm">
          <span className="mb-1 block text-slate-600">Job description</span>
          <textarea rows={14} className={input} value={form.description} onChange={set("description")} maxLength={MAX}
            placeholder="Paste the whole job post here..." />
          <span className="mt-1 block text-right text-xs text-slate-400">{form.description.length.toLocaleString()} / {MAX.toLocaleString()}</span>
        </label>
        <details className="rounded-lg border border-slate-200 p-4 text-sm">
          <summary className="cursor-pointer text-slate-600">Optional: title, company, city, link (we usually find these)</summary>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <input className={input} placeholder="Job title" value={form.title} onChange={set("title")} />
            <input className={input} placeholder="Company" value={form.company} onChange={set("company")} />
            <input className={input} placeholder="City" value={form.location} onChange={set("location")} />
            <input className={input} placeholder="Link to the post (https://...)" value={form.source_url} onChange={set("source_url")} />
          </div>
        </details>
        {paste.isError && (
          <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {errors.length ? errors.map((e, i) => <p key={i}>{e.loc}: {e.msg}</p>) : paste.error.message}
          </div>
        )}
        <button disabled={tooShort || paste.isPending}
          className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50">
          {paste.isPending ? "Saving..." : "Check my match"}
        </button>
      </form>
    </main>
  );
}
