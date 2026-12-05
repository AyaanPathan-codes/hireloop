import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { jobFromUrl, pasteJob } from "../api/jobs.js";
import { ClipboardPaste } from "lucide-react";
import { Page } from "../components/ui.jsx";

const input = "w-full rounded-lg border border-slate-300 bg-surface px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 transition focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20";
const primary = "rounded-lg bg-ink px-4 py-2 text-sm font-medium text-on-ink transition hover:bg-ink/90 disabled:opacity-50";
const MAX = 20000;
const isUrl = (s) => /^https?:\/\/\S+\.\S+/i.test(s.trim());
// Sites that don't allow apps to read their pages: the user copies the text instead (same list as the server).
const PASTE_ONLY = { "linkedin.com": "LinkedIn", "naukri.com": "Naukri", "indeed.com": "Indeed", "indeed.co.in": "Indeed",
  "glassdoor.com": "Glassdoor", "glassdoor.co.in": "Glassdoor" };
const pasteOnlySite = (url) => {
  try {
    const host = new URL(url.trim()).hostname.toLowerCase();
    return Object.entries(PASTE_ONLY).find(([h]) => host === h || host.endsWith(`.${h}`))?.[1] ?? null;
  } catch { return null; }
};

export default function JobNew() {
  const [mode, setMode] = useState("link");
  const [url, setUrl] = useState("");
  const [notice, setNotice] = useState(null); // why we switched to the text form
  const [site, setSite] = useState(null); // "LinkedIn" etc. when the link must be copied by hand
  const [clipError, setClipError] = useState(false);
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
        setSite(null);
        setMode("text");
      }
    },
  });
  const fromText = useMutation({
    mutationFn: () => pasteJob(Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v.trim() || null]))),
    onSuccess: done,
  });
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submitLink = () => {
    const name = pasteOnlySite(url);
    if (!name) return fromLink.mutate();
    setSite(name); // no request: we never fetch these sites
    setNotice(null);
    setForm((f) => ({ ...f, source_url: url.trim() }));
    setMode("text");
  };

  const pasteClipboard = async () => {
    setClipError(false);
    try {
      const text = await navigator.clipboard.readText();
      if (text.trim()) setForm((f) => ({ ...f, description: text.slice(0, MAX) }));
      else setClipError(true);
    } catch {
      setClipError(true);
    }
  };
  const textErrors = fromText.error?.status === 422 ? fromText.error.details?.errors ?? [] : [];

  return (
    <Page icon={ClipboardPaste} title="Add a job" width="max-w-3xl" back={{ to: "/jobs", label: "Jobs" }}
      subtitle="We read the job, pick out the skills it asks for and show how well you match. Only you can see jobs you add.">
      <div className="inline-flex rounded-lg bg-slate-100 p-1 text-sm">
        {[["link", "Paste a link"], ["text", "Paste the text"]].map(([m, label]) => (
          <button key={m} type="button" onClick={() => { setMode(m); setNotice(null); setSite(null); }}
            className={`rounded-md px-4 py-1.5 ${mode === m ? "bg-surface font-medium text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"}`}>
            {label}
          </button>
        ))}
      </div>

      {mode === "link" ? (
        <form className="mt-5 space-y-3" onSubmit={(e) => { e.preventDefault(); submitLink(); }}>
          <input className={input} type="url" autoFocus placeholder="https://jobs.lever.co/company/..." value={url}
            onChange={(e) => setUrl(e.target.value)} />
          <p className="text-xs text-slate-500">
            Any job link works: company career pages, Greenhouse, Lever, Ashby, LinkedIn, Naukri. For LinkedIn and Naukri
            we'll walk you through a quick copy and paste.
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
          {site && <CopySteps site={site} url={form.source_url} />}
          {notice && <p className="rounded-md bg-amber-50 p-3 text-sm text-amber-800">{notice}</p>}
          <div className="block text-sm">
            <div className="mb-1 flex items-center justify-between gap-2">
              <span className="text-slate-600">Job description</span>
              <button type="button" onClick={pasteClipboard}
                className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50">
                Paste from clipboard
              </button>
            </div>
            {clipError && (
              <p className="mb-2 text-xs text-amber-700">Couldn't read the clipboard. Click in the box and press Ctrl+V (or long-press, Paste).</p>
            )}
            <textarea rows={14} className={input} value={form.description} onChange={set("description")} maxLength={MAX}
              autoFocus={!!notice || !!site} placeholder="Paste the whole job post here..." />
            <span className="mt-1 block text-right text-xs text-slate-400">{form.description.length.toLocaleString()} / {MAX.toLocaleString()}</span>
          </div>
          <details className="rounded-lg border border-slate-200 p-4 text-sm" open={!!form.source_url && !site}>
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
    </Page>
  );
}

function CopySteps({ site, url }) {
  return (
    <div className="rounded-xl border border-indigo-100 bg-indigo-50/60 p-4 text-sm">
      <p className="font-medium text-slate-900">{site} doesn't let apps read its job pages, so copy it in 3 steps:</p>
      <ol className="mt-2 space-y-1.5 text-slate-700">
        <li>
          1. <a href={url} target="_blank" rel="noopener noreferrer" className="font-medium text-indigo-600 hover:underline">Open the job on {site} ↗</a>
        </li>
        <li>2. Select the job title and description ({site === "LinkedIn" ? "click “See more” first" : "the whole post"}) and copy it.</li>
        <li>3. Come back and click <span className="font-medium">Paste from clipboard</span> below.</li>
      </ol>
      <p className="mt-2 text-xs text-slate-500">We save the link with the job, so adding it again opens the same job.</p>
    </div>
  );
}
