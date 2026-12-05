import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getQuota, listTailors, startTailor } from "../api/tailor.js";

// Job page: start a tailored resume for this job, and list the ones already made for it.
export default function TailorCard({ job }) {
  const [pages, setPages] = useState(1);
  const navigate = useNavigate();
  const qc = useQueryClient();
  const quota = useQuery({ queryKey: ["tailor-quota"], queryFn: getQuota });
  const previous = useQuery({ queryKey: ["tailors", job.id], queryFn: () => listTailors(job.id) });
  const start = useMutation({
    mutationFn: () => startTailor(job.id, pages),
    onSuccess: (t) => {
      qc.invalidateQueries({ queryKey: ["tailor-quota"] });
      qc.invalidateQueries({ queryKey: ["tailors"] });
      navigate(`/tailor/${t.id}`);
    },
  });

  const ready = job.analysis_status === "ready";
  const left = quota.data?.left;
  const missing = start.error?.code === "PROFILE_INCOMPLETE" ? start.error.details?.missing ?? [] : [];

  return (
    <div className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-4">
      <h2 className="font-medium text-slate-900">Tailored resume</h2>
      <p className="mt-1 text-sm text-slate-600">
        Your profile, reordered and reworded for this job. Nothing is added that isn't in your profile.
      </p>
      <div className="mt-3 inline-flex rounded-md border border-slate-300 bg-white p-0.5 text-sm" role="group" aria-label="Pages">
        {[1, 2].map((n) => (
          <button key={n} type="button" onClick={() => setPages(n)}
            className={`rounded px-3 py-1 ${pages === n ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"}`}>
            {n} page{n > 1 ? "s" : ""}
          </button>
        ))}
      </div>
      <button
        onClick={() => start.mutate()}
        disabled={!ready || start.isPending || left === 0}
        className="mt-3 w-full rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
      >
        {start.isPending ? "Starting..." : "Tailor my resume"}
      </button>
      {quota.data && (
        <p className={`mt-1.5 text-xs ${left === 0 ? "text-red-600" : "text-slate-500"}`}>
          {left === 0
            ? `You've used all ${quota.data.limit} free resumes this month.`
            : `${left} of ${quota.data.limit} free this month`}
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
          <ul className="mt-1 space-y-1 text-sm">
            {previous.data.map((t) => (
              <li key={t.id}>
                <Link to={`/tailor/${t.id}`} className="text-indigo-700 hover:underline">
                  {new Date(t.created_at).toLocaleDateString("en-IN", { day: "numeric", month: "short" })} ·{" "}
                  {t.pages_requested} page{t.pages_requested > 1 ? "s" : ""}
                </Link>
                <span className={`ml-2 text-xs ${t.status === "failed" ? "text-red-600" : "text-slate-400"}`}>
                  {t.status === "building" ? "building..." : t.status === "failed" ? "failed" : ""}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
