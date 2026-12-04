import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { getJob } from "../api/jobs.js";
import { FitBadge, LevelBadge } from "../components/JobBadges.jsx";

export default function JobDetail() {
  const { id } = useParams();
  const job = useQuery({
    queryKey: ["job", id],
    queryFn: () => getJob(id),
    refetchInterval: (q) => (q.state.data?.analysis_status === "pending" ? 2000 : false),
  });
  const j = job.data;

  if (job.isError) return <main className="mx-auto max-w-4xl px-4 py-8 text-red-600">{job.error.message}</main>;
  if (!j) return <main className="mx-auto max-w-4xl px-4 py-8 text-slate-500">Loading...</main>;

  const required = groupAlternatives(j.skills.filter((s) => s.importance === "required"));
  const nice = j.skills.filter((s) => s.importance === "nice_to_have");

  return (
    <main className="mx-auto max-w-4xl px-4 py-8">
      <Link to="/jobs" className="text-sm text-slate-500 hover:text-slate-800">← Jobs</Link>
      <div className="mt-2 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-medium text-slate-900">{j.title || "Untitled job"}</h1>
          <p className="text-slate-500">{[j.company, j.location].filter(Boolean).join(" · ")}</p>
        </div>
        {j.source_url && (
          <a href={j.source_url} target="_blank" rel="noopener noreferrer" className="text-sm text-indigo-600 hover:underline">
            Open original post ↗
          </a>
        )}
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <LevelBadge level={j.experience_label} min={j.experience_min_years} max={j.experience_max_years} />
        <FitBadge fit={j.fit} status={j.analysis_status} />
      </div>
      {j.fit_warning && (
        <p className="mt-3 rounded-md bg-amber-50 p-3 text-sm text-amber-800">⚠ {j.fit_warning}</p>
      )}

      <div className="mt-6 grid gap-6 md:grid-cols-[1fr_18rem]">
        <section className="order-2 md:order-1">
          <h2 className="mb-2 font-medium text-slate-900">Job description</h2>
          <div className="whitespace-pre-wrap rounded-xl border border-slate-200 p-4 text-sm leading-relaxed text-slate-700">
            {j.description}
          </div>
        </section>

        <aside className="order-1 space-y-4 md:order-2">
          {j.analysis_status === "pending" && (
            <div className="rounded-xl border border-slate-200 p-4 text-sm text-slate-500">Reading the job's skills...</div>
          )}
          {j.analysis_status === "failed" && (
            <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              We couldn't read this job's skills. Paste it again to retry.
            </div>
          )}
          {j.fit && (
            <div className="rounded-xl border border-slate-200 p-4">
              <h2 className="font-medium text-slate-900">Your match</h2>
              <ul className="mt-2 space-y-1 text-sm text-slate-600">
                {j.fit.reasons.map((r) => <li key={r}>{r}</li>)}
              </ul>
              {j.fit.missing.length > 0 && (
                <Link to="/profile" className="mt-3 inline-block text-sm text-indigo-600 hover:underline">
                  Have one of the missing skills? Add it to your profile →
                </Link>
              )}
            </div>
          )}
          {required.length > 0 && (
            <SkillList title="Required skills" groups={required} />
          )}
          {nice.length > 0 && <SkillList title="Good to have" groups={nice.map((s) => [s])} />}
        </aside>
      </div>
    </main>
  );
}

function groupAlternatives(skills) {
  const groups = new Map();
  skills.forEach((s, i) => {
    const key = s.alt_group ?? `single-${i}`;
    groups.set(key, [...(groups.get(key) ?? []), s]);
  });
  return [...groups.values()];
}

function SkillList({ title, groups }) {
  return (
    <div className="rounded-xl border border-slate-200 p-4">
      <h2 className="mb-2 font-medium text-slate-900">{title}</h2>
      <ul className="space-y-1.5 text-sm">
        {groups.map((g) => {
          const have = g.some((s) => s.have);
          return (
            <li key={g.map((s) => s.name).join("|")} className="flex items-start gap-2">
              <span className={have ? "text-emerald-600" : "text-slate-300"}>{have ? "✓" : "○"}</span>
              <span className={have ? "text-slate-800" : "text-slate-500"}>
                {g.map((s, i) => (
                  <span key={s.name}>{i > 0 && <span className="text-slate-400"> or </span>}
                    <span className={s.have ? "font-medium" : ""}>{s.name}</span></span>
                ))}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
