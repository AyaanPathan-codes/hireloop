import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Briefcase, FileStack, Globe, Loader2, Plus, Trash2, TrendingUp, Trophy } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { deleteTailor, getQuota, listTailors } from "../api/tailor.js";
import { AtsRing, useCountUp } from "../components/AtsMeter.jsx";
import Avatar from "../components/Avatar.jsx";
import { Empty, Page, Segmented, btn } from "../components/ui.jsx";

const when = (iso) =>
  new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
const pagesOf = (t) => t.pages || t.pages_requested;
const titleOf = (t) => (t.job_id ? t.job_title || "Job" : "General ATS-friendly resume");

// One tailored resume in a short list (used on the job page).
export function ResumeRow({ t }) {
  const after = t.ats_after?.score;
  return (
    <li>
      <Link to={`/tailor/${t.id}`} className="flex items-center gap-3 rounded-lg px-1 py-2 transition hover:bg-slate-50">
        {t.status === "ready" && after != null ? <AtsRing score={after} size={40} animate={false} /> : <Status t={t} size="h-10 w-10" />}
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm text-slate-700">
            {when(t.created_at)} · {pagesOf(t)} page{pagesOf(t) > 1 ? "s" : ""} · {t.source === "upload" ? `from ${t.source_name || "upload"}` : "from profile"}
          </span>
          {t.status === "failed" && <span className="block truncate text-xs text-red-600">{t.error}</span>}
        </span>
      </Link>
    </li>
  );
}

function Status({ t, size }) {
  return (
    <span className={`flex shrink-0 items-center justify-center rounded-full bg-slate-100 text-[10px] text-slate-500 ${size}`}>
      {t.status === "building" ? <Loader2 size={16} className="animate-spin text-violet-500" /> : t.status === "failed" ? "failed" : "-"}
    </span>
  );
}

// Two clicks: the bin, then "Delete?" within a few seconds.
function DeleteButton({ onDelete }) {
  const [sure, setSure] = useState(false);
  return (
    <button type="button" title="Delete" aria-label="Delete"
      onClick={(e) => { e.preventDefault(); if (sure) onDelete(); else { setSure(true); setTimeout(() => setSure(false), 4000); } }}
      className={`absolute right-3 top-3 z-10 flex h-7 items-center gap-1 rounded-lg px-2 text-xs font-medium transition ${sure
        ? "animate-pop bg-red-600 text-white"
        : "text-slate-400 opacity-100 hover:bg-red-50 hover:text-red-600 sm:opacity-0 sm:group-hover:opacity-100 sm:focus:opacity-100"}`}>
      <Trash2 size={13} /> {sure && "Delete?"}
    </button>
  );
}

// A card: mini page with the score, then the job, when, length, source and the ATS lift.
function ResumeCard({ t, i, onDelete }) {
  const after = t.ats_after?.score;
  const before = t.ats_before?.score;
  const lift = after != null && before != null ? after - before : null;
  return (
    <li className="group relative animate-fade-up" style={{ animationDelay: `${Math.min(i, 12) * 45}ms` }}>
      <Link to={`/tailor/${t.id}`}
        className="flex h-full flex-col rounded-2xl border border-slate-200 bg-surface p-4 transition duration-200 hover:-translate-y-0.5 hover:border-violet-300 hover:shadow-lg hover:shadow-violet-500/10">
        <div className="flex items-start gap-3">
          {/* a small page, with the score on it */}
          <div className="relative h-[4.5rem] w-14 shrink-0 overflow-hidden rounded-md border border-slate-200 bg-slate-50 p-1.5">
            {[80, 55, 0, 90, 70, 85, 60].map((w, k) => (
              <div key={k} className={`mb-1 h-[3px] rounded-full ${w ? "bg-slate-200" : ""}`} style={{ width: `${w}%` }} />
            ))}
            <span className="absolute bottom-0.5 right-0.5 rounded bg-surface px-1 text-[9px] font-semibold text-slate-500 shadow-sm">{pagesOf(t)}p</span>
          </div>
          <div className="min-w-0 flex-1 pr-8">
            <p className="truncate text-sm font-semibold text-slate-900">{titleOf(t)}</p>
            <p className="mt-0.5 flex items-center gap-1.5 truncate text-[13px] text-slate-500">
              {t.job_id ? <>{t.company && <Avatar name={t.company} size={16} />}{t.company || "Job"}</>
                : <><Globe size={13} /> Any job</>}
            </p>
            <p className="mt-1 truncate text-xs text-slate-400">
              {when(t.created_at)} · {t.source === "upload" ? `from ${t.source_name || "upload"}` : "from profile"}
            </p>
          </div>
        </div>

        <div className="mt-4 flex items-end gap-3 border-t border-slate-100 pt-3">
          {t.status === "ready" && after != null ? (
            <>
              <AtsRing score={after} size={44} label="" />
              <div className="min-w-0 flex-1">
                <p className="text-xs text-slate-500">ATS score</p>
                {lift != null && (
                  <p className="text-[13px] tabular-nums text-slate-700">
                    {before} → <span className="font-semibold">{after}</span>
                    {lift > 0 && <span className="ml-1.5 inline-flex items-center gap-0.5 rounded-md bg-emerald-50 px-1.5 text-xs font-semibold text-emerald-700"><TrendingUp size={11} /> +{lift}</span>}
                  </p>
                )}
              </div>
              {t.cut?.length > 0 && <span className="text-xs text-slate-400">{t.cut.length} cut to fit</span>}
            </>
          ) : (
            <>
              <Status t={t} size="h-11 w-11" />
              <p className={`min-w-0 flex-1 truncate text-[13px] ${t.status === "failed" ? "text-red-600" : "text-slate-500"}`}>
                {t.status === "building" ? "Building your resume…" : t.status === "failed" ? t.error || "Couldn't build it" : ""}
              </p>
            </>
          )}
        </div>
      </Link>
      {onDelete && t.status !== "building" && <DeleteButton onDelete={() => onDelete(t)} />}
    </li>
  );
}

function Stat({ icon: Icon, label, value, suffix = "", i }) {
  const n = useCountUp(value ?? 0);
  return (
    <div className="animate-fade-up rounded-xl border border-slate-200 bg-surface px-4 py-3" style={{ animationDelay: `${i * 60}ms` }}>
      <p className="flex items-center gap-1.5 text-xs text-slate-500"><Icon size={13} className="text-violet-500" /> {label}</p>
      <p className="mt-1 text-xl font-semibold tabular-nums text-slate-900">{value == null ? "–" : `${n}${suffix}`}</p>
    </div>
  );
}

export default function Resumes() {
  const qc = useQueryClient();
  const [show, setShow] = useState("all");
  const list = useQuery({ queryKey: ["tailors", "all"], queryFn: () => listTailors(), refetchInterval: (q) =>
    q.state.data?.some((t) => t.status === "building") ? 3000 : false });
  const quota = useQuery({ queryKey: ["tailor-quota"], queryFn: getQuota });
  const remove = useMutation({
    mutationFn: (t) => deleteTailor(t.id),
    onSuccess: (_, t) => {
      qc.setQueryData(["tailors", "all"], (old) => old?.filter((x) => x.id !== t.id));
      qc.invalidateQueries({ queryKey: ["tailors"] });
    },
  });

  const all = list.data ?? [];
  const shown = all.filter((t) => show === "all" || (show === "job" ? t.job_id : !t.job_id));
  const stats = useMemo(() => {
    const ready = all.filter((t) => t.status === "ready" && t.ats_after);
    const lifts = ready.filter((t) => t.ats_before).map((t) => t.ats_after.score - t.ats_before.score);
    return {
      count: all.length,
      lift: lifts.length ? Math.round(lifts.reduce((a, b) => a + b, 0) / lifts.length) : null,
      best: ready.length ? Math.max(...ready.map((t) => t.ats_after.score)) : null,
    };
  }, [all]);

  return (
    <Page icon={FileStack} title="My resumes"
      subtitle="Every resume you've made, newest first. Open one to download or change it."
      actions={<>
        {quota.data && <span className="text-xs text-slate-500">{quota.data.left} of {quota.data.limit} free left this month</span>}
        <Link to="/ats-resume" className={btn.ai}><Plus size={15} /> New resume</Link>
      </>}>
      {all.length > 0 && (
        <div className="mb-6 grid grid-cols-3 gap-3">
          <Stat i={0} icon={FileStack} label="Resumes made" value={stats.count} />
          <Stat i={1} icon={TrendingUp} label="Average ATS lift" value={stats.lift} suffix=" pts" />
          <Stat i={2} icon={Trophy} label="Best ATS score" value={stats.best} />
        </div>
      )}
      {all.length > 0 && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <Segmented value={show} onChange={setShow} size="sm"
            options={[["all", `All ${all.length}`], ["job", `For a job ${all.filter((t) => t.job_id).length}`], ["general", `General ${all.filter((t) => !t.job_id).length}`]]} />
          <p className="text-xs text-slate-400">Deleting one doesn't give back a free resume.</p>
        </div>
      )}
      {list.isLoading && (
        <ul className="grid gap-3 sm:grid-cols-2">
          {[0, 1, 2, 3].map((i) => (
            <li key={i} className="h-40 animate-shimmer rounded-2xl bg-[linear-gradient(90deg,var(--color-slate-50),var(--color-slate-100),var(--color-slate-50))] bg-[length:200%_100%]" />
          ))}
        </ul>
      )}
      {list.isError && <p className="text-sm text-red-600">{list.error.message}</p>}
      {remove.isError && <p className="mb-3 text-sm text-red-600">{remove.error.message}</p>}
      {list.data?.length === 0 && (
        <Empty icon={FileStack} title="No resumes yet"
          text="Paste any job description and get a resume in its words, or open a job and click Tailor my resume."
          action={<div className="flex gap-2"><Link to="/ats-resume" className={btn.ai}>Make my first resume</Link>
            <Link to="/jobs" className={btn.outline}><Briefcase size={14} /> Browse jobs</Link></div>} />
      )}
      {shown.length > 0 && (
        <ul className="grid gap-3 sm:grid-cols-2">
          {shown.map((t, i) => <ResumeCard key={t.id} t={t} i={i} onDelete={(x) => remove.mutate(x)} />)}
        </ul>
      )}
    </Page>
  );
}
