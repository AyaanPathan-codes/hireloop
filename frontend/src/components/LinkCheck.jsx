import { useMutation, useQuery } from "@tanstack/react-query";
import { getLinkCheck, startLinkCheck } from "../api/profile.js";

// Starts a background link check and polls until the worker finishes it.
export default function LinkCheck() {
  const start = useMutation({ mutationFn: startLinkCheck });
  const jobId = start.data?.job_id;
  const job = useQuery({
    queryKey: ["link-check", jobId],
    queryFn: () => getLinkCheck(jobId),
    enabled: Boolean(jobId),
    refetchInterval: (q) => (["done", "failed"].includes(q.state.data?.status) ? false : 1500),
  });
  const status = job.data?.status ?? start.data?.status;
  const busy = start.isPending || status === "queued" || status === "running";

  return (
    <div className="rounded-lg border border-slate-200 p-4">
      <div className="flex items-center justify-between gap-4">
        <p className="text-sm text-slate-600">Check that your saved links open (save first).</p>
        <button type="button" onClick={() => start.mutate()} disabled={busy}
          className="rounded-md border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50 disabled:opacity-50">
          {busy ? "Checking..." : "Check my links"}
        </button>
      </div>
      {start.isError && <p className="mt-2 text-sm text-red-600">{start.error.message}</p>}
      {status === "failed" && <p className="mt-2 text-sm text-red-600">The check failed. Try again later.</p>}
      {status === "done" && (
        <ul className="mt-3 space-y-1 text-sm">
          {job.data.links.length === 0 && <li className="text-slate-500">No links saved yet.</li>}
          {job.data.links.map((l) => (
            <li key={l.url} className="flex gap-2">
              <span className={l.ok ? "text-green-600" : "text-red-600"}>{l.ok ? "✓" : "✗"}</span>
              <span className="truncate">{l.url}</span>
              {l.note && <span className="text-slate-400">({l.note})</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
