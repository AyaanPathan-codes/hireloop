import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { answerSkill } from "../api/skills.js";
import { useProfile } from "../hooks/useProfile.js";

// Ask-first dialog (core rule 1): a skill the AI thinks is related to the profile is never used
// until the user says yes and where they used it. Answers are saved, so each skill is asked once.
export default function SkillCheckDialog({ skills, jobId, onClose }) {
  const [index, setIndex] = useState(0);
  const [answered, setAnswered] = useState(0);
  const dialog = useRef(null);
  const qc = useQueryClient();

  useEffect(() => {
    dialog.current?.showModal();
  }, []);

  const finish = () => {
    if (answered) {
      qc.invalidateQueries({ queryKey: ["job", jobId] });
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["profile"] });
      qc.invalidateQueries({ queryKey: ["skill-answers"] });
    }
    onClose();
  };
  const next = (didAnswer) => {
    if (didAnswer) setAnswered((n) => n + 1);
    if (index + 1 < skills.length) setIndex(index + 1);
    else setIndex(skills.length);
  };
  const skill = skills[index];

  return (
    <dialog
      ref={dialog}
      onCancel={(e) => { e.preventDefault(); finish(); }}
      className="w-[calc(100%-2rem)] max-w-md rounded-2xl p-0 shadow-xl backdrop:bg-black/50"
    >
      <div className="p-6">
        <div className="flex items-center justify-between text-xs text-slate-400">
          <span>Confirm your skills</span>
          {skill && <span>{index + 1} of {skills.length}</span>}
        </div>
        {skill ? (
          <Question key={skill.name} skill={skill} onDone={next} />
        ) : (
          <div className="mt-4">
            <h2 className="text-sm font-semibold text-slate-900">All done</h2>
            <p className="mt-1 text-sm text-slate-600">
              {answered
                ? "Your answers are saved. We won't ask about these skills again."
                : "No answers saved. You can confirm these skills any time from this job."}
            </p>
            <button onClick={finish} className="mt-5 w-full rounded-lg bg-ink px-4 py-2 text-sm font-medium text-on-ink transition hover:bg-ink/90">
              Back to the job
            </button>
          </div>
        )}
      </div>
      {skill && (
        <div className="flex justify-between border-t border-slate-100 px-6 py-3">
          <button onClick={() => next(false)} className="text-sm text-slate-500 hover:text-slate-800">Skip for now</button>
          <button onClick={finish} className="text-sm text-slate-500 hover:text-slate-800">Close</button>
        </div>
      )}
    </dialog>
  );
}

function Question({ skill, onDone }) {
  const profile = useProfile();
  const [step, setStep] = useState("ask"); // ask | where
  const [place, setPlace] = useState("");
  const [other, setOther] = useState("");
  const [detail, setDetail] = useState("");

  const save = useMutation({
    mutationFn: ({ decision, evidence }) => answerSkill(skill.name, decision, evidence),
    onSuccess: () => onDone(true),
  });

  const places = [
    ...(profile.data?.projects ?? []).filter((p) => p.name).map((p) => `Project: ${p.name}`),
    ...(profile.data?.experiences ?? []).filter((x) => x.company).map((x) => `${x.role || "Internship"} at ${x.company}`),
    ...(profile.data?.positions ?? []).filter((x) => x.organization).map((x) => `${x.role}, ${x.organization}`),
  ];
  const where = place === "__other" ? other.trim() : place;
  const evidence = [where, detail.trim()].filter(Boolean).join(": ").slice(0, 300);

  if (step === "ask") {
    return (
      <div className="mt-4">
        <h2 className="text-sm font-semibold text-slate-900">Have you used {skill.name}?</h2>
        {skill.evidence && (
          <p className="mt-1 text-sm text-slate-500">
            Your profile suggests it might be: <span className="text-slate-700">{skill.evidence}</span>
          </p>
        )}
        <p className="mt-3 text-xs text-slate-400">
          We only put a skill on your resume when you say yes and tell us where you used it.
        </p>
        {save.isError && <p className="mt-3 text-sm text-red-600">{save.error.message}</p>}
        <div className="mt-5 grid grid-cols-2 gap-3">
          <button
            onClick={() => setStep("where")}
            className="rounded-lg bg-ink px-4 py-2 text-sm font-medium text-on-ink transition hover:bg-ink/90"
          >
            Yes, I have
          </button>
          <button
            disabled={save.isPending}
            onClick={() => save.mutate({ decision: "declined" })}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            {save.isPending ? "Saving..." : "No, not yet"}
          </button>
        </div>
      </div>
    );
  }

  return (
    <form
      className="mt-4"
      onSubmit={(e) => { e.preventDefault(); if (where) save.mutate({ decision: "confirmed", evidence }); }}
    >
      <h2 className="text-sm font-semibold text-slate-900">Where did you use {skill.name}?</h2>
      <div className="mt-3 space-y-1.5">
        {places.map((p) => (
          <Choice key={p} value={p} checked={place === p} onChange={setPlace}>{p}</Choice>
        ))}
        <Choice value="__other" checked={place === "__other"} onChange={setPlace}>Somewhere else</Choice>
        {place === "__other" && (
          <input
            autoFocus
            maxLength={120}
            value={other}
            onChange={(e) => setOther(e.target.value)}
            placeholder="e.g. College course project, hackathon, online course"
            className="w-full rounded-lg border border-slate-300 bg-surface px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 transition focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          />
        )}
      </div>
      <label className="mt-4 block text-sm text-slate-600">
        What did you do with it? <span className="text-slate-400">(optional)</span>
        <input
          maxLength={150}
          value={detail}
          onChange={(e) => setDetail(e.target.value)}
          placeholder={`e.g. Used ${skill.name} to ...`}
          className="mt-1 w-full rounded-lg border border-slate-300 bg-surface px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 transition focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
        />
      </label>
      {save.isError && <p className="mt-3 text-sm text-red-600">{save.error.message}</p>}
      <div className="mt-5 flex items-center gap-3">
        <button
          disabled={!where || save.isPending}
          className="flex-1 rounded-lg bg-ink px-4 py-2 text-sm font-medium text-on-ink transition hover:bg-ink/90 disabled:opacity-50"
        >
          {save.isPending ? "Saving..." : "Confirm"}
        </button>
        <button type="button" onClick={() => setStep("ask")} className="text-sm text-slate-600 hover:text-slate-900">
          Back
        </button>
      </div>
    </form>
  );
}

function Choice({ value, checked, onChange, children }) {
  return (
    <label
      className={`flex cursor-pointer items-center gap-2 rounded-md border px-3 py-2 text-sm ${
        checked ? "border-indigo-500 bg-indigo-50 text-indigo-900" : "border-slate-200 text-slate-700 hover:bg-slate-50"
      }`}
    >
      <input type="radio" name="where" className="accent-indigo-600" checked={checked} onChange={() => onChange(value)} />
      <span className="truncate">{children}</span>
    </label>
  );
}
