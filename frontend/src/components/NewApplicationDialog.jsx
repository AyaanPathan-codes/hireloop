import { useMutation, useQueryClient } from "@tanstack/react-query";
import { X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { STATUSES, addApplication } from "../api/applications.js";

// Track a job found outside Hireloop (company site, LinkedIn, a friend).
export default function NewApplicationDialog({ status = "applied", onClose }) {
  const dialog = useRef(null);
  const qc = useQueryClient();
  const [f, setF] = useState({ company: "", title: "", job_url: "", status });
  useEffect(() => dialog.current?.showModal(), []);
  const add = useMutation({
    mutationFn: () => addApplication({ ...f, job_url: f.job_url || null }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["applications"] }); onClose(); },
  });
  const field = "h-9 w-full rounded-lg border border-slate-300 px-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20";
  const label = "text-xs font-medium text-slate-600";

  return (
    <dialog ref={dialog} onCancel={(e) => { e.preventDefault(); onClose(); }}
      className="w-[calc(100%-2rem)] max-w-md rounded-2xl p-0 shadow-xl backdrop:bg-slate-900/40">
      <form className="p-6" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">New application</h2>
            <p className="mt-0.5 text-sm text-slate-500">
              For a job outside Hireloop. Found it here? Use <span className="font-medium">Save</span> on the job page.
            </p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close" className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"><X size={18} /></button>
        </div>
        <div className="mt-5 space-y-3">
          <div>
            <label htmlFor="na-company" className={label}>Company</label>
            <input id="na-company" required autoFocus maxLength={200} value={f.company}
              onChange={(e) => setF({ ...f, company: e.target.value })} className={`mt-1 ${field}`} />
          </div>
          <div>
            <label htmlFor="na-title" className={label}>Job title</label>
            <input id="na-title" required maxLength={300} value={f.title}
              onChange={(e) => setF({ ...f, title: e.target.value })} className={`mt-1 ${field}`} />
          </div>
          <div>
            <label htmlFor="na-url" className={label}>Link to the job <span className="font-normal text-slate-400">(optional)</span></label>
            <input id="na-url" type="url" maxLength={1000} value={f.job_url} placeholder="https://"
              onChange={(e) => setF({ ...f, job_url: e.target.value })} className={`mt-1 ${field}`} />
          </div>
          <div>
            <p className={label}>Stage</p>
            <div className="mt-1 grid grid-cols-5 gap-1 rounded-lg border border-slate-300 p-0.5 text-xs" role="group">
              {STATUSES.map((s) => (
                <button key={s.key} type="button" onClick={() => setF({ ...f, status: s.key })}
                  className={`rounded-md py-1.5 font-medium ${f.status === s.key ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"}`}>
                  {s.label}
                </button>
              ))}
            </div>
          </div>
        </div>
        {add.isError && <p className="mt-3 text-sm text-red-600">{add.error.message}</p>}
        <div className="mt-6 flex items-center justify-between gap-2">
          <Link to="/jobs/new" onClick={onClose} className="text-sm text-slate-500 hover:text-slate-800">Paste the job description instead</Link>
          <button disabled={add.isPending} className="h-9 rounded-lg bg-slate-900 px-4 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50">
            {add.isPending ? "Adding..." : "Add"}
          </button>
        </div>
      </form>
    </dialog>
  );
}
