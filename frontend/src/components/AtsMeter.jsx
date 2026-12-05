import { useState } from "react";

// ATS score (services/ats.py): a ring with the score, then each check with its fix.
const tone = (score) =>
  score >= 75 ? ["text-emerald-600", "stroke-emerald-500"] : score >= 50 ? ["text-amber-600", "stroke-amber-500"] : ["text-red-600", "stroke-red-500"];

export function AtsRing({ score, size = 64, label = "ATS" }) {
  const [text, stroke] = tone(score);
  const r = 26;
  const c = 2 * Math.PI * r;
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg viewBox="0 0 64 64" className="h-full w-full -rotate-90">
        <circle cx="32" cy="32" r={r} fill="none" strokeWidth="6" className="stroke-slate-100" />
        <circle cx="32" cy="32" r={r} fill="none" strokeWidth="6" strokeLinecap="round" className={stroke}
          strokeDasharray={c} strokeDashoffset={c * (1 - score / 100)} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center leading-none">
        <span className={`font-semibold tabular-nums ${text}`} style={{ fontSize: size * 0.28 }}>{score}</span>
        <span className="mt-0.5 text-[10px] uppercase tracking-wide text-slate-400">{label}</span>
      </div>
    </div>
  );
}

export function AtsChecks({ ats, open: startOpen = false }) {
  const [open, setOpen] = useState(startOpen);
  return (
    <div>
      <button type="button" onClick={() => setOpen(!open)} className="text-xs font-medium text-indigo-600 hover:underline">
        {open ? "Hide details" : "How it's scored"}
      </button>
      {open && (
        <p className="mt-2 rounded-md bg-slate-50 p-2 text-xs text-slate-500">
          An estimate from the checks ATS like Workday, Greenhouse and Lever run: can they find the job's skills
          (in its spelling), the usual headings, your contact details and numbers in your bullets. No ATS publishes
          one official score, so treat it as a guide; the job-skill parts count most.
        </p>
      )}
      {open && (
        <ul className="mt-2 space-y-2">
          {ats.checks.map((c) => (
            <li key={c.name} className="text-sm">
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-slate-800">
                  <span className={c.ok ? "text-emerald-600" : "text-amber-600"}>{c.ok ? "✓" : "!"}</span> {c.name}
                </span>
                <span className="shrink-0 text-xs tabular-nums text-slate-400">{c.points}/{c.out_of}</span>
              </div>
              <p className="text-xs text-slate-500">{c.detail}</p>
              {c.fix && <p className="text-xs text-amber-700">{c.fix}</p>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function AtsMeter({ ats, title = "ATS score", note }) {
  if (!ats) return null;
  return (
    <div className="rounded-xl border border-slate-200 p-4">
      <div className="flex items-center gap-4">
        <AtsRing score={ats.score} />
        <div className="min-w-0">
          <h2 className="font-medium text-slate-900">{title}</h2>
          {note && <p className="text-xs text-slate-500">{note}</p>}
          {ats.matched && (
            <p className="mt-0.5 text-xs text-slate-500">
              {ats.matched.length} of {ats.matched.length + ats.missing.length} job skills found
            </p>
          )}
        </div>
      </div>
      {ats.missing?.length > 0 && (
        <p className="mt-3 text-xs text-slate-500">
          <span className="font-medium text-slate-700">Not on your resume:</span> {ats.missing.slice(0, 10).join(", ")}
          {ats.missing.length > 10 && ` +${ats.missing.length - 10} more`}
        </p>
      )}
      <div className="mt-2"><AtsChecks ats={ats} /></div>
    </div>
  );
}
