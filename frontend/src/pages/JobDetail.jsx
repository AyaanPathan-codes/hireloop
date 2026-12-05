import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { getJob, pasteJob, updateJob } from "../api/jobs.js";
import { FitBadge, LevelBadge, MatchMeter } from "../components/JobBadges.jsx";
import SkillCheckDialog from "../components/SkillCheckDialog.jsx";
import TailorCard from "../components/TailorCard.jsx";
import AtsMeter from "../components/AtsMeter.jsx";
import TrackCard from "../components/TrackCard.jsx";

export default function JobDetail() {
  const { id } = useParams();
  const job = useQuery({
    queryKey: ["job", id],
    queryFn: () => getJob(id),
    refetchInterval: (q) =>
      q.state.data?.analysis_status === "pending" || q.state.data?.fit?.matching === "checking" ? 2000 : false,
  });
  const j = job.data;
  const [editing, setEditing] = useState(false);
  const [asking, setAsking] = useState(null); // skills shown in the ask-first dialog

  if (job.isError) return <main className="mx-auto max-w-4xl px-4 py-8 text-red-600">{job.error.message}</main>;
  if (!j) return <main className="mx-auto max-w-4xl px-4 py-8 text-slate-500">Loading...</main>;

  const required = groupAlternatives(j.skills.filter((s) => s.importance === "required"));
  const nice = j.skills.filter((s) => s.importance === "nice_to_have");
  const toConfirm = j.skills.filter((s) => s.status === "ask");

  return (
    <main className="mx-auto max-w-4xl px-4 py-8">
      <Link to="/jobs" className="text-sm text-slate-500 hover:text-slate-800">← Jobs</Link>
      <div className="mt-2 flex flex-wrap items-start justify-between gap-4">
        {editing ? (
          <BasicsForm job={j} onDone={() => setEditing(false)} />
        ) : (
          <div>
            <h1 className={`text-2xl font-medium ${j.title ? "text-slate-900" : "text-slate-400"}`}>
              {j.title || (j.analysis_status === "pending" ? "Reading job..." : "Untitled job")}
            </h1>
            <p className="text-slate-500">{[j.company, j.location].filter(Boolean).join(" · ")}</p>
            {j.editable && j.analysis_status !== "pending" && (
              <button onClick={() => setEditing(true)} className="mt-1 text-sm text-indigo-600 hover:underline">
                {j.title && j.company ? "Edit details" : "Add the missing title or company"}
              </button>
            )}
          </div>
        )}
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
      {j.closed && (
        <p className="mt-3 rounded-md bg-slate-100 p-3 text-sm text-slate-600">
          This job is no longer listed on the company's site. It may have closed.
        </p>
      )}
      {j.fit_warning && (
        <p className="mt-3 rounded-md bg-amber-50 p-3 text-sm text-amber-800">⚠ {j.fit_warning}</p>
      )}

      <div className="mt-6 grid gap-6 md:grid-cols-[1fr_18rem]">
        <section className="order-2 md:order-1">
          <h2 className="mb-2 font-medium text-slate-900">Job description</h2>
          {j.source === "adzuna" && <PreviewNotice job={j} />}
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
              <MatchMeter fit={j.fit} />
              <ul className="mt-2 space-y-1 text-sm text-slate-600">
                {j.fit.reasons.map((r) => <li key={r}>{r}</li>)}
              </ul>
              <MatchingNote state={j.fit.matching} />
              {toConfirm.length > 0 && (
                <div className="mt-3 rounded-lg bg-amber-50 p-3">
                  <p className="text-sm text-amber-800">
                    You may know {toConfirm.length === 1 ? toConfirm[0].name : `${toConfirm.length} more skills`} from
                    your profile. Confirm before {toConfirm.length === 1 ? "it goes" : "they go"} on a resume.
                  </p>
                  <button
                    onClick={() => setAsking(toConfirm)}
                    className="mt-2 rounded-md bg-amber-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-amber-700"
                  >
                    Confirm {toConfirm.length === 1 ? "skill" : `${toConfirm.length} skills`}
                  </button>
                </div>
              )}
              {j.fit.missing.length > 0 && (
                <Link to="/profile" className="mt-3 inline-block text-sm text-indigo-600 hover:underline">
                  Have one of the missing skills? Add it to your profile →
                </Link>
              )}
            </div>
          )}
          <TrackCard job={j} />
          <AtsMeter ats={j.ats} title="ATS score for this job" note="Your profile as it is. Tailoring uses the job's wording to raise it." />
          {j.analysis_status !== "failed" && <TailorCard job={j} />}
          {required.length > 0 && (
            <SkillList title="Required skills" groups={required} onAsk={(s) => setAsking([s])} />
          )}
          {nice.length > 0 && <SkillList title="Good to have" groups={nice.map((s) => [s])} onAsk={(s) => setAsking([s])} />}
        </aside>
      </div>
      {asking && <SkillCheckDialog skills={asking} jobId={j.id} onClose={() => setAsking(null)} />}
    </main>
  );
}

function BasicsForm({ job, onDone }) {
  const [form, setForm] = useState({ title: job.title ?? "", company: job.company ?? "", location: job.location ?? "" });
  const qc = useQueryClient();
  const save = useMutation({
    mutationFn: () => updateJob(job.id, form),
    onSuccess: (updated) => {
      qc.setQueryData(["job", job.id], updated);
      qc.invalidateQueries({ queryKey: ["jobs"] });
      onDone();
    },
  });
  const input = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none";
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  return (
    <form className="w-full max-w-xl space-y-2" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <input className={`${input} text-base font-medium`} placeholder="Job title" value={form.title} onChange={set("title")} autoFocus />
      <div className="grid gap-2 sm:grid-cols-2">
        <input className={input} placeholder="Company" value={form.company} onChange={set("company")} />
        <input className={input} placeholder="City" value={form.location} onChange={set("location")} />
      </div>
      {save.isError && <p className="text-sm text-red-600">{save.error.message}</p>}
      <div className="flex gap-3">
        <button disabled={save.isPending} className="rounded-md bg-indigo-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50">
          {save.isPending ? "Saving..." : "Save"}
        </button>
        <button type="button" onClick={onDone} className="text-sm text-slate-600 hover:text-slate-900">Cancel</button>
      </div>
    </form>
  );
}

// Adzuna's API shares only the first lines of a post: matching needs the full text, pasted by the user.
function PreviewNotice({ job }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const navigate = useNavigate();
  const save = useMutation({
    mutationFn: () => pasteJob({ description: text, title: job.title, company: job.company, location: job.location }),
    onSuccess: (created) => navigate(`/jobs/${created.id}`),
  });
  return (
    <div className="mb-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
      <p>
        <span className="font-medium">This is only a preview.</span> Adzuna shares just the first few lines of the
        post, so we can't see most of the skills it asks for.
      </p>
      {!open ? (
        <div className="mt-2 flex flex-wrap gap-3">
          {job.source_url && (
            <a href={job.source_url} target="_blank" rel="noopener noreferrer" className="font-medium text-amber-800 underline">
              1. Open the full post ↗
            </a>
          )}
          <button onClick={() => setOpen(true)} className="font-medium text-amber-800 underline">
            2. Paste it here for a full match
          </button>
        </div>
      ) : (
        <form className="mt-3" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <textarea
            autoFocus
            rows={8}
            maxLength={20000}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Paste the whole job description from the original post"
            className="w-full rounded-md border border-amber-300 bg-surface px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:outline-none"
          />
          {save.isError && <p className="mt-1 text-red-600">{save.error.message}</p>}
          <div className="mt-2 flex items-center gap-3">
            <button
              disabled={text.trim().length < 50 || save.isPending}
              className="rounded-md bg-indigo-600 px-4 py-1.5 font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {save.isPending ? "Saving..." : "Use full post"}
            </button>
            <button type="button" onClick={() => setOpen(false)} className="text-slate-600 hover:text-slate-900">Cancel</button>
            <span className="text-xs text-amber-700">Saved to your jobs; only you see it.</span>
          </div>
        </form>
      )}
    </div>
  );
}

function MatchingNote({ state }) {
  const text = {
    checking: "Checking the rest of your profile with AI...",
    ai: "Checked against your skills, coursework, projects and experience.",
    ai_failed: "AI check unavailable right now; showing exact matches only.",
  }[state];
  return text ? <p className={`mt-2 text-xs ${state === "checking" ? "animate-pulse text-indigo-600" : "text-slate-400"}`}>{text}</p> : null;
}

const RANK = { have: 0, ask: 1, checking: 2, gap: 3 };
const MARK = {
  have: ["✓", "text-emerald-600"],
  ask: ["?", "text-amber-600"],
  checking: ["…", "text-indigo-400"],
  gap: ["○", "text-slate-300"],
};

function groupAlternatives(skills) {
  const groups = new Map();
  skills.forEach((s, i) => {
    const key = s.alt_group ?? `single-${i}`;
    groups.set(key, [...(groups.get(key) ?? []), s]);
  });
  return [...groups.values()];
}

function SkillList({ title, groups, onAsk }) {
  return (
    <div className="rounded-xl border border-slate-200 p-4">
      <h2 className="mb-2 font-medium text-slate-900">{title}</h2>
      <ul className="space-y-1.5 text-sm">
        {groups.map((g) => {
          const best = [...g].sort((a, b) => RANK[a.status] - RANK[b.status])[0];
          const [mark, color] = MARK[best.status] ?? MARK.gap;
          return (
            <li key={g.map((s) => s.name).join("|")} className="flex items-start gap-2">
              <span className={`w-3 shrink-0 text-center font-medium ${color}`}>{mark}</span>
              <span className="min-w-0">
                <span className={best.status === "have" ? "text-slate-800" : "text-slate-500"}>
                  {g.map((s, i) => (
                    <span key={s.name}>{i > 0 && <span className="text-slate-400"> or </span>}
                      <span className={s === best && s.status === "have" ? "font-medium" : ""}>{s.name}</span></span>
                  ))}
                </span>
                {best.evidence && (
                  <span className="block truncate text-xs text-slate-400" title={best.evidence}>
                    {best.status === "ask" ? "Maybe: " : ""}{best.evidence}
                  </span>
                )}
                {best.status === "ask" && (
                  <button onClick={() => onAsk(best)} className="text-xs font-medium text-amber-700 hover:underline">
                    Have you used it?
                  </button>
                )}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
