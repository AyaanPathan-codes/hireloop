import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  STATUSES, deleteApplication, fromDateInput, toDateInput, updateApplication,
} from "../api/applications.js";
import { listTailors } from "../api/tailor.js";
import ReferralDialog from "./ReferralDialog.jsx";

// Edit one tracked job: status, dates, notes, the resume used. Saves when you press Save.
export default function ApplicationDialog({ app, onClose }) {
  const dialog = useRef(null);
  const qc = useQueryClient();
  const [form, setForm] = useState({
    status: app.status, applied: toDateInput(app.applied_at), follow: toDateInput(app.follow_up_at),
    notes: app.notes || "", resume: app.tailored_resume_id || "",
  });
  const [sure, setSure] = useState(false);
  const [referral, setReferral] = useState(false);
  useEffect(() => dialog.current?.showModal(), []);
  const resumes = useQuery({ queryKey: ["tailors", app.job_id || "all"], queryFn: () => listTailors(app.job_id) });

  const done = () => { qc.invalidateQueries({ queryKey: ["applications"] }); onClose(); };
  const save = useMutation({
    mutationFn: () => {
      const body = { notes: form.notes, tailored_resume_id: form.resume || null };
      if (form.status !== app.status) body.status = form.status;
      if (form.applied !== toDateInput(app.applied_at)) body.applied_at = fromDateInput(form.applied);
      if (form.follow !== toDateInput(app.follow_up_at)) body.follow_up_at = fromDateInput(form.follow);
      return updateApplication(app.id, body);
    },
    onSuccess: done,
  });
  const remove = useMutation({ mutationFn: () => deleteApplication(app.id), onSuccess: done });
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const field = "w-full rounded-lg border border-slate-300 bg-surface px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 transition focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20";
  const label = "text-xs font-medium text-slate-600";

  if (referral) return <ReferralDialog job={{ id: app.job_id, title: app.title, company: app.company }} onClose={() => setReferral(false)} />;

  return (
    <dialog ref={dialog} onCancel={(e) => { e.preventDefault(); onClose(); }}
      className="w-[calc(100%-2rem)] max-w-lg rounded-2xl p-0 shadow-xl backdrop:bg-black/50">
      <form className="p-6" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <h2 className="truncate text-sm font-semibold text-slate-900">{app.title}</h2>
            <p className="truncate text-sm text-slate-500">{app.company}{app.location ? ` · ${app.location}` : ""}</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close" className="rounded-md px-2 text-xl leading-none text-slate-400 hover:text-slate-700">×</button>
        </div>
        <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
          {app.job_id && <Link to={`/jobs/${app.job_id}`} className="font-medium text-indigo-600 hover:underline">Open job</Link>}
          {app.job_url && <a href={app.job_url} target="_blank" rel="noreferrer" className="font-medium text-indigo-600 hover:underline">Job posting ↗</a>}
          {app.job_id && <button type="button" onClick={() => setReferral(true)} className="font-medium text-indigo-600 hover:underline">Ask for a referral</button>}
        </div>

        <div className="mt-5 space-y-4">
          <div>
            <p className={label}>Stage</p>
            <div className="mt-1 grid grid-cols-5 gap-1 rounded-lg border border-slate-300 p-0.5 text-xs" role="group">
              {STATUSES.map((s) => (
                <button key={s.key} type="button" onClick={() => setForm({ ...form, status: s.key })}
                  className={`rounded px-1 py-1.5 font-medium ${form.status === s.key ? "bg-ink text-on-ink" : "text-slate-600 hover:text-slate-900"}`}>
                  {s.label}
                </button>
              ))}
            </div>
            {form.status === "applied" && app.status !== "applied" && !form.follow && (
              <p className="mt-1 text-xs text-slate-500">We'll set a follow-up reminder 7 days after you applied.</p>
            )}
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className={label} htmlFor="app-applied">Applied on</label>
              <input id="app-applied" type="date" value={form.applied} onChange={set("applied")} className={`mt-1 ${field}`} />
            </div>
            <div>
              <label className={label} htmlFor="app-follow">Follow up on</label>
              <input id="app-follow" type="date" value={form.follow} onChange={set("follow")} className={`mt-1 ${field}`} />
            </div>
          </div>
          <div>
            <label className={label} htmlFor="app-resume">Resume you sent</label>
            <select id="app-resume" value={form.resume} onChange={set("resume")} className={`mt-1 ${field}`}>
              <option value="">Not set</option>
              {resumes.data?.filter((t) => t.status === "ready").map((t) => (
                <option key={t.id} value={t.id}>
                  {t.job_id ? `${t.company || t.job_title}` : "General resume"} · {new Date(t.created_at).toLocaleDateString("en-IN", { day: "numeric", month: "short" })}
                  {t.ats_after ? ` · ATS ${t.ats_after.score}` : ""}
                </option>
              ))}
            </select>
            {form.resume && <Link to={`/tailor/${form.resume}`} className="mt-1 inline-block text-xs font-medium text-indigo-600 hover:underline">Open this resume</Link>}
          </div>
          <div>
            <label className={label} htmlFor="app-notes">Notes</label>
            <textarea id="app-notes" rows={4} maxLength={5000} value={form.notes} onChange={set("notes")}
              placeholder="Who you spoke to, interview rounds, salary discussed..." className={`mt-1 ${field}`} />
          </div>
        </div>

        {(save.isError || remove.isError) && <p className="mt-3 text-sm text-red-600">{(save.error || remove.error).message}</p>}
        <div className="mt-6 flex items-center gap-2">
          <button type="button" onClick={() => (sure ? remove.mutate() : setSure(true))}
            className={`rounded-md px-3 py-2 text-sm font-medium ${sure ? "bg-red-600 text-white hover:bg-red-700" : "text-slate-500 hover:bg-red-50 hover:text-red-600"}`}>
            {sure ? "Sure? Remove" : "Remove"}
          </button>
          <button type="button" onClick={onClose} className="ml-auto rounded-md px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50">Cancel</button>
          <button disabled={save.isPending} className="rounded-lg bg-ink px-4 py-2 text-sm font-medium text-on-ink transition hover:bg-ink/90 disabled:opacity-50">
            {save.isPending ? "Saving..." : "Save"}
          </button>
        </div>
      </form>
    </dialog>
  );
}
