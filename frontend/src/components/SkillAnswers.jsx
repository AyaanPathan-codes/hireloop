import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { answerSkill, forgetAnswer, listAnswers } from "../api/skills.js";

// Answers given in the job page's "Have you used it?" dialog. Changes save at once (not with the
// profile form); `skills`/`onSkillsChange` keep the form's skill list in step, because confirmed
// skills are listed there and saving the form would otherwise bring an undone one back.
export default function SkillAnswers({ skills, onSkillsChange }) {
  const answers = useQuery({ queryKey: ["skill-answers"], queryFn: listAnswers });
  if (!answers.data?.length) return null;
  const yes = answers.data.filter((a) => a.source === "confirmed");
  const no = answers.data.filter((a) => a.source === "declined");

  const has = (name) => skills.some((s) => s.toLowerCase() === name.toLowerCase());
  const sync = (name, inProfile) => {
    if (inProfile && !has(name)) onSkillsChange([...skills, name]);
    if (!inProfile && has(name)) onSkillsChange(skills.filter((s) => s.toLowerCase() !== name.toLowerCase()));
  };

  return (
    <section className="mt-8">
      <h2 className="mb-1 border-b border-slate-200 pb-2 text-sm font-semibold text-slate-900">Your skill answers</h2>
      <p className="mb-3 text-sm text-slate-500">
        What you told us on job pages. Changes here save straight away. Undo an answer and we'll ask again next time.
      </p>
      {yes.length > 0 && <Group title="You've used" items={yes} sync={sync} />}
      {no.length > 0 && <Group title="Not yet" items={no} sync={sync} />}
    </section>
  );
}

function Group({ title, items, sync }) {
  return (
    <div className="mb-4">
      <h3 className="mb-1.5 text-xs font-medium uppercase tracking-wide text-slate-400">{title}</h3>
      <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">
        {items.map((a) => <Answer key={a.skill_id} answer={a} sync={sync} />)}
      </ul>
    </div>
  );
}

function Answer({ answer, sync }) {
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [where, setWhere] = useState(answer.evidence ?? "");
  const done = () => {
    setEditing(false);
    qc.invalidateQueries({ queryKey: ["skill-answers"] });
    qc.invalidateQueries({ queryKey: ["job"] });
    qc.invalidateQueries({ queryKey: ["jobs"] });
  };
  const change = useMutation({
    mutationFn: ({ decision, evidence }) => answerSkill(answer.skill, decision, evidence),
    onSuccess: (saved) => { sync(answer.skill, saved.source !== "declined"); done(); },
  });
  const undo = useMutation({
    mutationFn: () => forgetAnswer(answer.skill_id),
    onSuccess: () => { if (answer.source === "confirmed") sync(answer.skill, false); done(); },
  });
  const busy = change.isPending || undo.isPending;
  const error = change.error || undo.error;
  const link = "text-xs font-medium text-indigo-600 hover:underline disabled:opacity-50";

  return (
    <li className="px-4 py-3 text-sm">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
        <div className="min-w-0">
          <span className="font-medium text-slate-900">{answer.skill}</span>
          {answer.source === "confirmed" && answer.evidence && !editing && (
            <span className="block truncate text-xs text-slate-500" title={answer.evidence}>{answer.evidence}</span>
          )}
        </div>
        {!editing && (
          <div className="flex shrink-0 gap-3">
            {answer.source === "confirmed" ? (
              <>
                <button type="button" disabled={busy} onClick={() => setEditing(true)} className={link}>Edit where</button>
                <button type="button" disabled={busy} onClick={() => change.mutate({ decision: "declined" })} className={link}>
                  Change to no
                </button>
              </>
            ) : (
              <button type="button" disabled={busy} onClick={() => setEditing(true)} className={link}>Change to yes</button>
            )}
            <button type="button" disabled={busy} onClick={() => undo.mutate()}
              className="text-xs text-slate-500 hover:text-slate-800 disabled:opacity-50">Undo</button>
          </div>
        )}
      </div>
      {editing && (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <input
            autoFocus
            maxLength={300}
            value={where}
            onChange={(e) => setWhere(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") { e.preventDefault(); if (where.trim()) change.mutate({ decision: "confirmed", evidence: where }); }
            }}
            placeholder="Where did you use it? e.g. Project: URL Shortener"
            className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
          />
          <button type="button" disabled={!where.trim() || busy}
            onClick={() => change.mutate({ decision: "confirmed", evidence: where })}
            className="rounded-lg bg-ink px-3 py-1.5 text-xs font-medium text-on-ink transition hover:bg-ink/90 disabled:opacity-50">
            {change.isPending ? "Saving..." : "Save"}
          </button>
          <button type="button" onClick={() => { setEditing(false); setWhere(answer.evidence ?? ""); }}
            className="text-xs text-slate-500 hover:text-slate-800">Cancel</button>
        </div>
      )}
      {error && <p className="mt-1 text-xs text-red-600">{error.message}</p>}
    </li>
  );
}
