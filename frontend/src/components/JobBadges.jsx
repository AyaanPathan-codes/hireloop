// Small labels shared by the job list and job detail pages.

const LEVEL = {
  fresher: ["Fresher-friendly", "bg-emerald-50 text-emerald-700 ring-emerald-200"],
  junior: ["Junior", "bg-sky-50 text-sky-700 ring-sky-200"],
  mid: ["Mid-level", "bg-violet-50 text-violet-700 ring-violet-200"],
  senior: ["Senior", "bg-slate-100 text-slate-700 ring-slate-200"],
  unknown: ["Experience not stated", "bg-slate-50 text-slate-500 ring-slate-200"],
};

const FIT = {
  "Good fit": "bg-emerald-600 text-white",
  "Stretch: worth applying": "bg-amber-500 text-white",
  "Not for you yet": "bg-slate-200 text-slate-700",
  "Not enough info": "bg-slate-50 text-slate-500 ring-1 ring-inset ring-slate-200",
};

const pill = "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium";

export function LevelBadge({ level, min, max }) {
  const [text, cls] = LEVEL[level] ?? LEVEL.unknown;
  const years = min != null ? ` · ${Number(min)}${max != null ? `-${Number(max)}` : "+"} yrs` : "";
  return <span className={`${pill} ring-1 ring-inset ${cls}`}>{text}{years}</span>;
}

export function FitBadge({ fit, status }) {
  if (status === "new") return <span className={`${pill} bg-indigo-50 text-indigo-600`}>Open to see your match</span>;
  if (status === "pending") return <span className={`${pill} bg-slate-100 text-slate-500`}>Analysing...</span>;
  if (status === "failed" || !fit) return null;
  return <span className={`${pill} ${FIT[fit.label] ?? FIT["Not for you yet"]}`}>{fit.label}</span>;
}
