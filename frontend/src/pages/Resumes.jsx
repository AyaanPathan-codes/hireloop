import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { deleteTailor, getQuota, listTailors } from "../api/tailor.js";
import { AtsRing } from "../components/AtsMeter.jsx";

const when = (iso) =>
  new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });

// One tailored resume in a list: which job, when, from what, how long, its ATS score.
export function ResumeRow({ t, compact = false, onDelete }) {
  const after = t.ats_after?.score;
  const before = t.ats_before?.score;
  return (
    <li className="group relative">
      <Link to={`/tailor/${t.id}`} className={`flex items-center gap-3 ${compact ? "py-2" : "rounded-xl border border-slate-200 p-4 pr-24 hover:border-indigo-300 hover:shadow-sm"}`}>
        {t.status === "ready" && after != null
          ? <AtsRing score={after} size={compact ? 40 : 52} />
          : <span className={`flex shrink-0 items-center justify-center rounded-full bg-slate-100 text-[10px] text-slate-500 ${compact ? "h-10 w-10" : "h-[52px] w-[52px]"}`}>
              {t.status === "building" ? "..." : t.status === "failed" ? "failed" : "-"}
            </span>}
        <span className="min-w-0 flex-1">
          {!compact && (
            <span className="block truncate font-medium text-slate-900">{t.job_id ? <>{t.job_title || "Job"}{t.company ? ` · ${t.company}` : ""}</> : "General ATS-friendly resume"}</span>
          )}
          <span className={`block truncate ${compact ? "text-sm text-slate-700" : "text-sm text-slate-500"}`}>
            {when(t.created_at)} · {t.pages || t.pages_requested} page{(t.pages || t.pages_requested) > 1 ? "s" : ""} ·{" "}
            {t.source === "upload" ? `from ${t.source_name || "upload"}` : "from profile"}
          </span>
          {t.status === "ready" && after != null && before != null && (
            <span className="block text-xs text-slate-400">
              ATS {before} → {after}{after > before ? ` (+${after - before})` : ""}
              {t.cut?.length ? ` · ${t.cut.length} cut` : ""}
            </span>
          )}
          {t.status === "failed" && <span className="block truncate text-xs text-red-600">{t.error}</span>}
        </span>
      </Link>
      {onDelete && t.status !== "building" && <DeleteButton onDelete={() => onDelete(t)} />}
    </li>
  );
}

// Two clicks: "Delete", then "Sure?" within a few seconds.
function DeleteButton({ onDelete }) {
  const [sure, setSure] = useState(false);
  return (
    <button type="button"
      onClick={() => { if (sure) onDelete(); else { setSure(true); setTimeout(() => setSure(false), 4000); } }}
      className={`absolute right-4 top-1/2 -translate-y-1/2 rounded-md px-2.5 py-1 text-xs font-medium ${sure
        ? "bg-red-600 text-white hover:bg-red-700"
        : "text-slate-400 opacity-100 hover:bg-red-50 hover:text-red-600 sm:opacity-0 sm:group-hover:opacity-100 sm:focus:opacity-100"}`}>
      {sure ? "Sure? Delete" : "Delete"}
    </button>
  );
}

export default function Resumes() {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["tailors", "all"], queryFn: () => listTailors() });
  const remove = useMutation({
    mutationFn: (t) => deleteTailor(t.id),
    onSuccess: (_, t) => {
      qc.setQueryData(["tailors", "all"], (old) => old?.filter((x) => x.id !== t.id));
      qc.invalidateQueries({ queryKey: ["tailors"] });
    },
  });
  const quota = useQuery({ queryKey: ["tailor-quota"], queryFn: getQuota });
  return (
    <main className="mx-auto max-w-3xl px-4 py-8">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h1 className="text-2xl font-medium text-slate-900">My resumes</h1>
        {quota.data && <span className="text-sm text-slate-500">{quota.data.left} of {quota.data.limit} free left this month</span>}
      </div>
      <div className="mt-1 flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-sm text-slate-500">Every resume you've made, newest first. Open one to download or change it. Deleting one doesn't give back a free resume.</p>
        <Link to="/ats-resume" className="text-sm font-medium text-indigo-600 hover:underline">+ New ATS resume</Link>
      </div>
      <ul className="mt-6 space-y-3">
        {list.isLoading && <p className="text-sm text-slate-500">Loading...</p>}
        {list.data?.length === 0 && (
          <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">
            No tailored resumes yet. Open a job and click <span className="font-medium">Tailor my resume</span>.{" "}
            <Link to="/jobs" className="text-indigo-600 hover:underline">Browse jobs →</Link>
          </div>
        )}
        {remove.isError && <p className="text-sm text-red-600">{remove.error.message}</p>}
        {list.data?.map((t) => <ResumeRow key={t.id} t={t} onDelete={(x) => remove.mutate(x)} />)}
      </ul>
    </main>
  );
}
