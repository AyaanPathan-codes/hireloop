import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getQuota, listSources, listTailors, startTailor, startTailorFromUpload } from "../api/tailor.js";
import { ResumeRow } from "../pages/Resumes.jsx";

// Job page: make a tailored resume for this job from the profile or an uploaded file,
// and list the ones already made for it.
export default function TailorCard({ job }) {
  const rec = job.recommended_pages ?? 1;
  const [pages, setPages] = useState(rec);
  const [source, setSource] = useState("profile"); // profile | new | "resume:<id>" | "upload:<id>"
  const [file, setFile] = useState(null);
  const fileInput = useRef(null);
  const navigate = useNavigate();
  const qc = useQueryClient();
  const quota = useQuery({ queryKey: ["tailor-quota"], queryFn: getQuota });
  const saved = useQuery({ queryKey: ["tailor-sources"], queryFn: listSources });
  const previous = useQuery({ queryKey: ["tailors", job.id], queryFn: () => listTailors(job.id) });
  const start = useMutation({
    mutationFn: () =>
      source === "new" ? startTailorFromUpload(job.id, pages, file)
        : startTailor(job.id, pages, source === "profile" ? null : source),
    onSuccess: (t) => {
      qc.invalidateQueries({ queryKey: ["tailor-sources"] });
      qc.invalidateQueries({ queryKey: ["tailor-quota"] });
      qc.invalidateQueries({ queryKey: ["tailors"] });
      navigate(`/tailor/${t.id}`);
    },
  });

  const ready = job.analysis_status === "ready";
  const left = quota.data?.left;
  const missing = start.error?.code === "PROFILE_INCOMPLETE" ? start.error.details?.missing ?? [] : [];
  const seg = (on) => `rounded px-3 py-1 ${on ? "bg-ink text-on-ink" : "text-slate-600 hover:text-slate-900"}`;

  return (
    <div className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-4">
      <h2 className="text-sm font-semibold text-slate-900">Tailored resume</h2>
      <p className="mt-1 text-sm text-slate-600">
        Reordered and reworded for this job, in its words. Nothing is added that you haven't done.
      </p>

      <p className="mt-3 text-xs font-medium text-slate-500">Start from</p>
      <select value={source} onChange={(e) => setSource(e.target.value)} aria-label="Resume to start from"
        className="mt-1 w-full rounded-lg border border-slate-300 bg-surface px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none">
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
      {source !== "profile" && source !== "new" && (
        <p className="mt-1 text-xs text-slate-500">Already read, so it starts right away. Your profile isn't changed.</p>
      )}
      {source === "new" && (
        <div className="mt-2">
          <input ref={fileInput} type="file" accept=".pdf,.docx" className="hidden"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          <button type="button" onClick={() => fileInput.current?.click()}
            className="w-full truncate rounded-md border border-dashed border-slate-300 bg-surface px-3 py-2 text-left text-sm text-slate-600 hover:border-indigo-400">
            {file ? file.name : "Choose a PDF or DOCX (max 5 MB)"}
          </button>
          <p className="mt-1 text-xs text-slate-500">Used for this job only. Your profile isn't changed.</p>
        </div>
      )}

      <p className="mt-3 text-xs font-medium text-slate-500">Length</p>
      <div className="mt-1 inline-flex rounded-lg border border-slate-300 bg-surface p-0.5 text-sm" role="group" aria-label="Pages">
        {[1, 2].map((n) => (
          <button key={n} type="button" onClick={() => setPages(n)} className={seg(pages === n)}>
            {n} page{n > 1 ? "s" : ""}{n === rec && <span className="ml-1 text-[10px] opacity-70">★</span>}
          </button>
        ))}
      </div>
      {job.pages_reason && (
        <p className={`mt-1 text-xs ${pages === rec ? "text-slate-500" : "text-amber-700"}`}>
          ★ {rec} page{rec > 1 ? "s" : ""}: {job.pages_reason}
          {pages !== rec && " You picked a different length."}
        </p>
      )}

      <button
        onClick={() => start.mutate()}
        disabled={!ready || start.isPending || left === 0 || (source === "new" && !file)}
        className="mt-4 w-full rounded-lg bg-gradient-to-r from-fuchsia-500 to-indigo-500 px-4 py-2 text-sm font-medium text-white shadow-sm shadow-fuchsia-500/20 transition hover:from-fuchsia-600 hover:to-indigo-600 disabled:opacity-50"
      >
        {start.isPending ? "Starting..." : "Tailor my resume"}
      </button>
      {quota.data && (
        <p className={`mt-1.5 text-xs ${left === 0 ? "text-red-600" : "text-slate-500"}`}>
          {left === 0 ? `You've used all ${quota.data.limit} free resumes this month.` : `${left} of ${quota.data.limit} free this month`}
        </p>
      )}
      {!ready && <p className="mt-1.5 text-xs text-slate-500">Available once we've read the job's skills.</p>}
      {start.isError && !missing.length && <p className="mt-2 text-sm text-red-600">{start.error.message}</p>}
      {missing.length > 0 && (
        <div className="mt-2 rounded-md bg-amber-50 p-3 text-sm text-amber-900">
          <p className="font-medium">Add these to your profile first:</p>
          <ul className="mt-1 list-disc pl-5">{missing.map((m) => <li key={m.field + m.message}>{m.message}</li>)}</ul>
          <Link to="/profile" className="mt-1 inline-block font-medium text-indigo-700 hover:underline">Open profile →</Link>
        </div>
      )}

      {previous.data?.length > 0 && (
        <div className="mt-4 border-t border-indigo-100 pt-3">
          <h3 className="text-xs font-medium uppercase tracking-wide text-slate-400">Made for this job</h3>
          <ul className="mt-1 divide-y divide-indigo-100">
            {previous.data.map((t) => <ResumeRow key={t.id} t={t} compact />)}
          </ul>
        </div>
      )}
    </div>
  );
}
