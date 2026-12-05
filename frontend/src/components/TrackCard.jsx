import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { STATUSES, addApplication, listApplications, markApplied, relativeDay, shortDate } from "../api/applications.js";
import ApplicationDialog from "./ApplicationDialog.jsx";
import ReferralDialog from "./ReferralDialog.jsx";

const TONE = {
  saved: "bg-slate-100 text-slate-700", applied: "bg-indigo-50 text-indigo-700", interview: "bg-amber-50 text-amber-800",
  offer: "bg-emerald-50 text-emerald-700", rejected: "bg-rose-50 text-rose-700",
};

// Job page: save the job to the tracker or mark it applied; ask someone there for a referral.
export default function TrackCard({ job }) {
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [referral, setReferral] = useState(false);
  const mine = useQuery({ queryKey: ["applications", job.id], queryFn: () => listApplications(job.id) });
  const app = mine.data?.[0];
  const refresh = () => qc.invalidateQueries({ queryKey: ["applications"] });

  const save = useMutation({ mutationFn: (status) => addApplication({ job_id: job.id, status }), onSuccess: refresh });
  const applied = useMutation({ mutationFn: () => markApplied(app.id), onSuccess: refresh });
  const busy = save.isPending || applied.isPending;
  const label = STATUSES.find((s) => s.key === app?.status)?.label;

  return (
    <div className="rounded-xl border border-slate-200 p-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-medium text-slate-900">Your application</h2>
        {app && <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${TONE[app.status]}`}>{label}</span>}
      </div>

      {!app && !mine.isLoading && (
        <>
          <p className="mt-1 text-sm text-slate-500">Track it on your board and get a follow-up reminder.</p>
          <div className="mt-3 grid grid-cols-2 gap-2">
            <button disabled={busy} onClick={() => save.mutate("saved")}
              className="rounded-md border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50">Save</button>
            <button disabled={busy} onClick={() => save.mutate("applied")}
              className="rounded-md bg-slate-900 px-3 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50">I applied</button>
          </div>
        </>
      )}

      {app && (
        <div className="mt-2 space-y-1 text-sm text-slate-600">
          {app.applied_at && <p>Applied {shortDate(app.applied_at)}</p>}
          {app.follow_up_at && (
            <p className={app.follow_up_due ? "font-medium text-amber-700" : ""}>Follow up {relativeDay(app.follow_up_at)}</p>
          )}
          {app.status === "saved" && (
            <button disabled={busy} onClick={() => applied.mutate()}
              className="mt-2 w-full rounded-md bg-slate-900 px-3 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50">I applied</button>
          )}
          <div className="flex gap-3 pt-1">
            <button onClick={() => setEditing(true)} className="text-sm font-medium text-indigo-600 hover:underline">Edit</button>
            <Link to="/tracker" className="text-sm font-medium text-indigo-600 hover:underline">Open tracker</Link>
          </div>
        </div>
      )}
      {(save.isError || applied.isError) && <p className="mt-2 text-sm text-red-600">{(save.error || applied.error).message}</p>}

      <button onClick={() => setReferral(true)}
        className="mt-3 w-full rounded-md border border-indigo-200 px-3 py-2 text-sm font-medium text-indigo-700 hover:bg-indigo-50">
        Ask someone there for a referral
      </button>

      {editing && app && <ApplicationDialog app={app} onClose={() => setEditing(false)} />}
      {referral && <ReferralDialog job={job} onClose={() => setReferral(false)} />}
    </div>
  );
}
