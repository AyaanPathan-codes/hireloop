import {
  AlignLeft, AtSign, BarChart3, CheckCircle2, ChevronDown, CircleAlert, FileText, KeyRound, LayoutList,
  MessageSquareText, Ruler, SpellCheck, Zap,
} from "lucide-react";
import { useEffect, useState } from "react";

// ATS score (backend services/ats.py): an animated ring, a breakdown bar per check with why it
// matters, how to fix it and the resume's own lines, and the job's keywords.

export const grade = (s) =>
  s >= 90 ? ["Excellent", "emerald"] : s >= 75 ? ["Strong", "emerald"] : s >= 55 ? ["Fair", "amber"] : ["Needs work", "red"];
const TONE = {
  emerald: { text: "text-emerald-600", stroke: "#10b981", bar: "bg-emerald-500", soft: "bg-emerald-50 text-emerald-700" },
  amber: { text: "text-amber-600", stroke: "#f59e0b", bar: "bg-amber-500", soft: "bg-amber-50 text-amber-700" },
  red: { text: "text-red-600", stroke: "#ef4444", bar: "bg-red-500", soft: "bg-red-50 text-red-700" },
};
const ratioTone = (r) => (r >= 0.9 ? "emerald" : r >= 0.55 ? "amber" : "red");
const ICONS = {
  "Job keywords": KeyRound, "Job's wording": SpellCheck, "Standard sections": LayoutList, "Contact details": AtSign,
  "Measurable impact": BarChart3, "Action verbs": Zap, "Bullet length": Ruler, "Clear language": MessageSquareText,
  Length: AlignLeft,
};

// Counts from 0 to `to` once (and again if `to` changes).
export function useCountUp(to, ms = 900) {
  const [n, setN] = useState(0);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { setN(to); return undefined; }
    let raf;
    const t0 = performance.now();
    const step = (t) => {
      const p = Math.min(1, (t - t0) / ms);
      setN(Math.round(to * (1 - (1 - p) ** 3)));
      if (p < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [to, ms]);
  return n;
}

export function AtsRing({ score, size = 64, label = "ATS", animate = true }) {
  const shown = useCountUp(score, animate ? 900 : 1);
  const tone = TONE[grade(score)[1]];
  const r = 26;
  const c = 2 * Math.PI * r;
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg viewBox="0 0 64 64" className="h-full w-full -rotate-90">
        <circle cx="32" cy="32" r={r} fill="none" strokeWidth="6" className="stroke-slate-100" />
        <circle cx="32" cy="32" r={r} fill="none" strokeWidth="6" strokeLinecap="round" stroke={tone.stroke}
          strokeDasharray={c} strokeDashoffset={c * (1 - shown / 100)} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center leading-none">
        <span className={`font-semibold tabular-nums ${tone.text}`} style={{ fontSize: size * 0.28 }}>{shown}</span>
        {label && <span className="mt-0.5 text-[10px] uppercase tracking-wide text-slate-400">{label}</span>}
      </div>
    </div>
  );
}

// One check: icon, name, animated bar, points; opens to why / what we found / how to fix / your lines.
function CheckRow({ c, i, startOpen }) {
  const [open, setOpen] = useState(startOpen);
  const ratio = c.out_of ? c.points / c.out_of : 0;
  const tone = TONE[ratioTone(ratio)];
  const Icon = ICONS[c.name] ?? FileText;
  const lost = c.out_of - c.points;
  return (
    <li className="animate-fade-up" style={{ animationDelay: `${i * 50}ms` }}>
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open}
        className="flex w-full items-center gap-3 rounded-lg px-2 py-2 text-left transition hover:bg-slate-50">
        <span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${c.ok ? TONE.emerald.soft : tone.soft}`}>
          <Icon size={14} />
        </span>
        <span className="min-w-0 flex-1">
          <span className="flex items-baseline justify-between gap-2">
            <span className="truncate text-[13px] font-medium text-slate-800">{c.name}</span>
            <span className="shrink-0 text-xs tabular-nums text-slate-500">
              {lost > 0 && <span className="mr-1.5 font-medium text-red-600">−{lost}</span>}
              {c.points}/{c.out_of}
            </span>
          </span>
          <span className="mt-1.5 block h-1.5 overflow-hidden rounded-full bg-slate-100">
            <span className={`block h-full origin-left animate-grow rounded-full ${tone.bar}`}
              style={{ width: `${ratio * 100}%`, animationDelay: `${100 + i * 70}ms` }} />
          </span>
        </span>
        <ChevronDown size={15} className={`shrink-0 text-slate-400 transition ${open ? "rotate-180" : ""}`} />
      </button>
      {open && (
        <div className="mb-2 ml-12 mr-2 animate-fade-in space-y-2 text-[13px]">
          <p className="text-slate-700">{c.detail}</p>
          {c.why && <p className="text-slate-500"><span className="font-medium text-slate-600">Why it matters: </span>{c.why}</p>}
          {c.fix && (
            <p className="rounded-lg bg-amber-50 px-3 py-2 text-amber-900">
              <span className="font-medium">How to fix: </span>{c.fix}
            </p>
          )}
          {c.examples?.length > 0 && (
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-slate-400">From your resume</p>
              <ul className="mt-1 space-y-1">
                {c.examples.map((e) => (
                  <li key={e} className="rounded-md border-l-2 border-amber-400 bg-slate-50 px-2.5 py-1.5 text-xs text-slate-600">{e}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </li>
  );
}

export function AtsChecks({ ats, open: startOpen = false }) {
  const [open, setOpen] = useState(startOpen);
  return (
    <div>
      <button type="button" onClick={() => setOpen(!open)} className="text-xs font-medium text-indigo-600 hover:underline">
        {open ? "Hide the breakdown" : "See the breakdown and fixes"}
      </button>
      {open && <ul className="mt-2 space-y-0.5">{ats.checks.map((c, i) => <CheckRow key={c.name} c={c} i={i} />)}</ul>}
    </div>
  );
}

export function Keywords({ ats }) {
  if (!ats.matched && !ats.missing) return null;
  const chip = "inline-flex animate-pop items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium";
  let n = 0;
  const delay = () => ({ animationDelay: `${Math.min(n++, 20) * 25}ms` });
  return (
    <div className="space-y-3">
      {ats.matched.length > 0 && (
        <div>
          <p className="text-xs font-medium text-slate-500">On your resume ({ats.matched.length})</p>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {ats.matched.map((k) => (
              <span key={k} style={delay()} className={`${chip} ${ats.reworded?.includes(k) ? "bg-amber-50 text-amber-700" : "bg-emerald-50 text-emerald-700"}`}
                title={ats.reworded?.includes(k) ? "Found, but not in the job's spelling" : "Found"}>
                <CheckCircle2 size={12} /> {k}{ats.reworded?.includes(k) && " *"}
              </span>
            ))}
          </div>
          {ats.reworded?.length > 0 && <p className="mt-1 text-xs text-slate-400">* found in a different spelling: write it the job's way.</p>}
        </div>
      )}
      {ats.missing.length > 0 && (
        <div>
          <p className="text-xs font-medium text-slate-500">Missing ({ats.missing.length})</p>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {ats.missing.map((k) => (
              <span key={k} style={delay()} className={`${chip} border border-dashed border-slate-300 text-slate-600`}>
                <CircleAlert size={12} className="text-red-500" /> {k}
              </span>
            ))}
          </div>
          <p className="mt-1 text-xs text-slate-400">Add only the ones you have really used, in a bullet that shows where.</p>
        </div>
      )}
    </div>
  );
}

// Full report: score card with the verdict and quick wins, then the breakdown.
export function AtsReport({ ats, withJob, jobTitle }) {
  const [label, color] = grade(ats.score);
  const wins = ats.checks.filter((c) => c.out_of - c.points > 0).sort((a, b) => (b.out_of - b.points) - (a.out_of - a.points));
  const gain = wins.reduce((s, c) => s + c.out_of - c.points, 0);
  return (
    <div className="grid gap-5 lg:grid-cols-[18rem_1fr]">
      <div className="space-y-4 lg:sticky lg:top-4 lg:self-start">
        <div className="relative animate-fade-up overflow-hidden rounded-2xl border border-slate-200 bg-surface p-5 text-center">
          <div aria-hidden="true" className="pointer-events-none absolute -top-16 left-1/2 h-40 w-40 -translate-x-1/2 rounded-full bg-violet-500/15 blur-3xl" />
          <div className="relative flex justify-center"><AtsRing score={ats.score} size={128} label="of 100" /></div>
          <p className={`relative mt-3 inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ${TONE[color].soft}`}>{label}</p>
          <p className="relative mt-2 text-sm font-medium text-slate-900">
            {withJob ? `ATS score for ${jobTitle || "this job"}` : "Format and writing score"}
          </p>
          <p className="relative mt-1 text-[13px] text-slate-500">
            {gain === 0 ? "Nothing to fix. Every check is full."
              : `${wins.length} thing${wins.length > 1 ? "s" : ""} to fix, worth up to +${gain} points.`}
          </p>
        </div>
        {!withJob && (
          <div className="animate-fade-up rounded-xl border border-indigo-200 bg-indigo-50 p-3 text-[13px] text-indigo-900" style={{ animationDelay: "120ms" }}>
            <p className="font-medium">This checks format and writing only.</p>
            <p className="mt-0.5 text-indigo-800">
              Real ATS rank you mostly by the job's keywords. Add a job description to see the full score.
            </p>
          </div>
        )}
        {wins.length > 0 && (
          <div className="animate-fade-up rounded-xl border border-slate-200 bg-surface p-4" style={{ animationDelay: "180ms" }}>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Biggest wins</p>
            <ol className="mt-2 space-y-2">
              {wins.slice(0, 3).map((c) => (
                <li key={c.name} className="flex items-start gap-2 text-[13px]">
                  <span className="mt-px shrink-0 rounded-md bg-emerald-50 px-1.5 py-0.5 text-xs font-semibold tabular-nums text-emerald-700">
                    +{c.out_of - c.points}
                  </span>
                  <span className="line-clamp-3 text-slate-700"><span className="font-medium">{c.name}:</span> {c.fix || c.detail}</span>
                </li>
              ))}
            </ol>
          </div>
        )}
      </div>

      <div className="space-y-5">
        {withJob && (
          <section className="animate-fade-up rounded-2xl border border-slate-200 bg-surface p-5">
            <h2 className="text-sm font-semibold text-slate-900">Job keywords</h2>
            <p className="mb-3 text-[13px] text-slate-500">The skills this job asks for, and whether an ATS finds them on your resume.</p>
            <Keywords ats={ats} />
          </section>
        )}
        <section className="animate-fade-up rounded-2xl border border-slate-200 bg-surface p-3 sm:p-4" style={{ animationDelay: "80ms" }}>
          <div className="px-2 pb-2">
            <h2 className="text-sm font-semibold text-slate-900">Score breakdown</h2>
            <p className="text-[13px] text-slate-500">Open a check to see why it matters, how to fix it, and the lines it's about.</p>
          </div>
          <ul className="space-y-0.5">
            {ats.checks.map((c, i) => <CheckRow key={c.name} c={c} i={i} startOpen={i === ats.checks.indexOf(wins[0])} />)}
          </ul>
          <p className="mt-3 border-t border-slate-100 px-2 pt-3 text-xs text-slate-400">
            An estimate from the checks ATS like Workday, Greenhouse and Lever run. No ATS publishes one official score,
            so use it as a guide.
          </p>
        </section>
      </div>
    </div>
  );
}

export default function AtsMeter({ ats, title = "ATS score", note }) {
  if (!ats) return null;
  return (
    <div className="rounded-xl border border-slate-200 bg-surface p-4">
      <div className="flex items-center gap-4">
        <AtsRing score={ats.score} />
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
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
