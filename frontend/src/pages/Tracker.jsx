import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import {
  STATUSES, addApplication, listApplications, relativeDay, shortDate, updateApplication,
} from "../api/applications.js";
import ApplicationDialog from "../components/ApplicationDialog.jsx";

const COLUMN = {
  saved: { dot: "bg-slate-400", ring: "ring-slate-300", empty: "Jobs you want to apply to" },
  applied: { dot: "bg-indigo-500", ring: "ring-indigo-300", empty: "Drag a card here when you apply" },
  interview: { dot: "bg-amber-500", ring: "ring-amber-300", empty: "Interviews in progress" },
  offer: { dot: "bg-emerald-500", ring: "ring-emerald-300", empty: "Offers. You've got this." },
  rejected: { dot: "bg-rose-400", ring: "ring-rose-300", empty: "Not this time" },
};

function Card({ a, onOpen, onDragStart }) {
  return (
    <li draggable onDragStart={(e) => onDragStart(e, a)} onClick={() => onOpen(a)}
      onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onOpen(a))}
      tabIndex={0} role="button"
      className="cursor-pointer rounded-lg border border-slate-200 bg-white p-3 shadow-sm transition hover:border-indigo-300 hover:shadow focus:outline-none focus:ring-2 focus:ring-indigo-400 active:cursor-grabbing">
      <p className="line-clamp-2 text-sm font-medium text-slate-900">{a.title}</p>
      <p className="mt-0.5 truncate text-xs text-slate-500">{a.company}{a.location ? ` · ${a.location}` : ""}</p>
      <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px]">
        {a.follow_up_due && (
          <span className="rounded-full bg-amber-100 px-2 py-0.5 font-medium text-amber-800">Follow up {relativeDay(a.follow_up_at)}</span>
        )}
        {!a.follow_up_due && a.follow_up_at && (
          <span className="text-slate-400">Follow up {shortDate(a.follow_up_at)}</span>
        )}
        {a.applied_at && !a.follow_up_at && <span className="text-slate-400">Applied {shortDate(a.applied_at)}</span>}
        {a.tailored_resume_id && <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-indigo-700">Resume attached</span>}
        {a.notes && <span className="text-slate-400" title="Has notes">✎</span>}
      </div>
    </li>
  );
}

function AddForm({ onDone }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ company: "", title: "", job_url: "", status: "applied" });
  const add = useMutation({
    mutationFn: () => addApplication({ ...f, job_url: f.job_url || null }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["applications"] }); onDone(); },
  });
  const field = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none";
  return (
    <form onSubmit={(e) => { e.preventDefault(); add.mutate(); }} className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
      <p className="text-sm font-medium text-slate-800">Add a job from somewhere else</p>
      <p className="text-xs text-slate-500">For jobs on Hireloop, use "Save" on the job page instead.</p>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        <input required maxLength={200} value={f.company} onChange={(e) => setF({ ...f, company: e.target.value })} placeholder="Company" className={field} />
        <input required maxLength={300} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} placeholder="Job title" className={field} />
        <input type="url" maxLength={1000} value={f.job_url} onChange={(e) => setF({ ...f, job_url: e.target.value })} placeholder="Link to the job (optional)" className={`${field} sm:col-span-2`} />
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })} aria-label="Stage" className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm">
          {STATUSES.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}
        </select>
        <button type="button" onClick={onDone} className="ml-auto rounded-md px-3 py-2 text-sm text-slate-600 hover:bg-white">Cancel</button>
        <button disabled={add.isPending} className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50">Add</button>
      </div>
      {add.isError && <p className="mt-2 text-sm text-red-600">{add.error.message}</p>}
    </form>
  );
}

export default function Tracker() {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["applications"], queryFn: () => listApplications() });
  const [open, setOpen] = useState(null);
  const [adding, setAdding] = useState(false);
  const [over, setOver] = useState(null);

  const move = useMutation({
    mutationFn: ({ a, status }) => updateApplication(a.id, { status }),
    onMutate: async ({ a, status }) => {  // move the card right away; the server fills in dates
      await qc.cancelQueries({ queryKey: ["applications"] });
      const before = qc.getQueryData(["applications"]);
      qc.setQueryData(["applications"], (old) => old?.map((x) => (x.id === a.id ? { ...x, status } : x)));
      return { before };
    },
    onError: (_e, _v, ctx) => qc.setQueryData(["applications"], ctx.before),
    onSettled: () => qc.invalidateQueries({ queryKey: ["applications"] }),
  });
  const followedUp = useMutation({  // "Done": next reminder in a week
    mutationFn: (a) => updateApplication(a.id, { follow_up_at: new Date(Date.now() + 7 * 86400000).toISOString() }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["applications"] }),
  });

  const apps = list.data ?? [];
  const due = apps.filter((a) => a.follow_up_due);
  const by = Object.fromEntries(STATUSES.map((s) => [s.key, apps.filter((a) => a.status === s.key)]));
  const weekAgo = Date.now() - 7 * 86400000;
  const thisWeek = apps.filter((a) => a.applied_at && new Date(a.applied_at) >= weekAgo).length;

  const onDragStart = (e, a) => { e.dataTransfer.setData("text/plain", a.id); e.dataTransfer.effectAllowed = "move"; };
  const onDrop = (e, status) => {
    e.preventDefault();
    setOver(null);
    const a = apps.find((x) => x.id === e.dataTransfer.getData("text/plain"));
    if (a && a.status !== status) move.mutate({ a, status });
  };

  return (
    <main className="mx-auto max-w-7xl px-4 py-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-medium text-slate-900">Tracker</h1>
          <p className="mt-1 text-sm text-slate-500">
            {apps.length ? `${apps.length} job${apps.length > 1 ? "s" : ""} · ${thisWeek} applied this week` : "Every job you're going for, in one place."}
            {" "}Drag cards between stages, or click one to edit.
          </p>
        </div>
        {!adding && (
          <button onClick={() => setAdding(true)} className="rounded-md border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
            + Add a job
          </button>
        )}
      </div>
      {adding && <AddForm onDone={() => setAdding(false)} />}

      {due.length > 0 && (
        <section className="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-4">
          <h2 className="text-sm font-medium text-amber-900">Time to follow up ({due.length})</h2>
          <p className="text-xs text-amber-800">A short, polite message a week after applying often gets a reply.</p>
          <ul className="mt-2 divide-y divide-amber-200/70">
            {due.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center gap-2 py-2 text-sm">
                <button onClick={() => setOpen(a)} className="min-w-0 flex-1 truncate text-left text-amber-950 hover:underline">
                  <span className="font-medium">{a.title}</span> · {a.company}
                  <span className="text-amber-700"> · due {relativeDay(a.follow_up_at)}</span>
                </button>
                <button onClick={() => followedUp.mutate(a)} disabled={followedUp.isPending}
                  className="rounded-md border border-amber-300 bg-white px-2.5 py-1 text-xs font-medium text-amber-900 hover:bg-amber-100">
                  Done, remind me in a week
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {list.isLoading && <p className="mt-8 text-sm text-slate-500">Loading...</p>}
      {list.isError && <p className="mt-8 text-sm text-red-600">{list.error.message}</p>}
      {list.data && apps.length === 0 && !adding && (
        <div className="mt-8 rounded-xl border border-dashed border-slate-300 p-10 text-center">
          <p className="font-medium text-slate-800">Nothing tracked yet</p>
          <p className="mt-1 text-sm text-slate-500">
            Open a job and click <span className="font-medium">Save</span> or <span className="font-medium">I applied</span>,
            or add one you found elsewhere.
          </p>
          <Link to="/jobs" className="mt-3 inline-block text-sm font-medium text-indigo-600 hover:underline">Browse jobs →</Link>
        </div>
      )}

      {apps.length > 0 && (
        <div className="mt-6 -mx-4 overflow-x-auto px-4 pb-4">
          <div className="grid min-w-[60rem] grid-cols-5 gap-3">
            {STATUSES.map((s) => (
              <section key={s.key}
                onDragOver={(e) => { e.preventDefault(); setOver(s.key); }}
                onDragLeave={() => setOver((o) => (o === s.key ? null : o))}
                onDrop={(e) => onDrop(e, s.key)}
                className={`flex min-h-[24rem] flex-col rounded-xl bg-slate-50 p-2 transition ${over === s.key ? `ring-2 ${COLUMN[s.key].ring}` : ""}`}>
                <h2 className="flex items-center gap-2 px-1.5 py-1 text-sm font-medium text-slate-700">
                  <span className={`h-2 w-2 rounded-full ${COLUMN[s.key].dot}`} />
                  {s.label}
                  <span className="ml-auto rounded-full bg-white px-2 text-xs tabular-nums text-slate-500">{by[s.key].length}</span>
                </h2>
                <ul className="mt-1 flex flex-1 flex-col gap-2">
                  {by[s.key].map((a) => <Card key={a.id} a={a} onOpen={setOpen} onDragStart={onDragStart} />)}
                  {by[s.key].length === 0 && (
                    <li className="flex flex-1 items-center justify-center rounded-lg border border-dashed border-slate-200 p-4 text-center text-xs text-slate-400">
                      {COLUMN[s.key].empty}
                    </li>
                  )}
                </ul>
              </section>
            ))}
          </div>
        </div>
      )}

      {open && <ApplicationDialog key={open.id} app={open} onClose={() => setOpen(null)} />}
    </main>
  );
}
