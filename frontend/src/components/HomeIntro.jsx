import { FileSearch, Gauge, KanbanSquare, Sparkles, Upload, X } from "lucide-react";
import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

const FEATURES = [
  { icon: Sparkles, title: "Tailored resume", tag: "In the job's own words", to: "/ats-resume",
    text: "Paste any job and get a 1-2 page resume that uses its keywords. Nothing you haven't done is added." },
  { icon: Gauge, title: "ATS check", tag: "Score and fixes", to: "/ats",
    text: "See how applicant tracking systems read your resume, with or without a job description." },
  { icon: KanbanSquare, title: "Application tracker", tag: "Follow-ups and referrals", to: "#board",
    text: "Every application on one board, with reminders to follow up and referral messages to send." },
];

const GRID = {
  backgroundImage: "linear-gradient(var(--color-slate-200) 1px, transparent 1px), linear-gradient(90deg, var(--color-slate-200) 1px, transparent 1px)",
  backgroundSize: "56px 56px",
  maskImage: "radial-gradient(ellipse 75% 85% at 50% 0%, black 30%, transparent 100%)",
  WebkitMaskImage: "radial-gradient(ellipse 75% 85% at 50% 0%, black 30%, transparent 100%)",
};

// Home intro: what GetTailrd does, a drop zone for a quick ATS check, and the three main tools.
// Returning users can hide it; a slim bar brings it back.
export default function HomeIntro() {
  const [hidden, setHidden] = useState(() => localStorage.getItem("home-intro") === "hidden");
  const [over, setOver] = useState(false);
  const input = useRef(null);
  const navigate = useNavigate();
  const check = (file) => file && navigate("/ats", { state: { file } });
  const hide = (h) => { localStorage.setItem("home-intro", h ? "hidden" : "shown"); setHidden(h); };

  if (hidden) {
    return (
      <div className="flex items-center gap-3 border-b border-slate-200 px-6 py-2.5 text-[13px]">
        <Sparkles size={14} className="text-fuchsia-500" />
        <span className="text-slate-600">Tailor a resume for any job, check its ATS score, track it here.</span>
        <Link to="/ats-resume" className="font-medium text-indigo-600 hover:underline">Make a resume</Link>
        <button onClick={() => hide(false)} className="ml-auto text-slate-400 hover:text-slate-700">Show intro</button>
      </div>
    );
  }

  return (
    <section className="relative overflow-hidden border-b border-slate-200">
      {/* grid lines and a soft glow, like a blueprint */}
      <div aria-hidden="true" className="pointer-events-none absolute inset-0" style={GRID} />
      <div aria-hidden="true" className="pointer-events-none absolute -left-24 -top-32 h-80 w-80 rounded-full bg-fuchsia-500/15 blur-3xl dark:bg-fuchsia-500/25" />
      <div aria-hidden="true" className="pointer-events-none absolute -right-24 -top-24 h-80 w-80 rounded-full bg-indigo-500/15 blur-3xl dark:bg-indigo-500/25" />

      <button onClick={() => hide(true)} aria-label="Hide intro" title="Hide intro"
        className="absolute right-4 top-4 z-10 rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700">
        <X size={16} />
      </button>

      <div className="relative mx-auto max-w-4xl px-6 pb-6 pt-8 text-center">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-300 bg-surface/70 px-3 py-1 text-xs font-medium text-slate-700 backdrop-blur">
          <Sparkles size={12} className="text-fuchsia-500" /> AI-powered, and it never invents skills
        </span>
        <h1 className="mt-4 bg-gradient-to-r from-fuchsia-500 via-violet-500 to-indigo-500 bg-clip-text text-3xl font-semibold tracking-tight text-transparent sm:text-4xl">
          A resume tailored to every job
        </h1>
        <p className="mx-auto mt-2 max-w-xl text-sm text-slate-500">
          Paste a job, get a resume in its exact words, check your ATS score, and track every application in one place.
        </p>

        <div
          onDragOver={(e) => { e.preventDefault(); setOver(true); }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); check(e.dataTransfer.files?.[0]); }}
          className={`mx-auto mt-5 max-w-md rounded-xl border border-dashed px-6 py-4 backdrop-blur transition ${over
            ? "border-fuchsia-400 bg-fuchsia-50" : "border-slate-300 bg-surface/60"}`}>
          <FileSearch size={20} className="mx-auto text-slate-400" />
          <p className="mt-2 text-[13px] text-slate-600">Drop your resume here to check its ATS score</p>
          <p className="text-xs text-slate-400">PDF or DOCX, up to 5 MB. Nothing is saved.</p>
          <input ref={input} type="file" accept=".pdf,.docx" className="hidden" onChange={(e) => check(e.target.files?.[0])} />
          <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
            <button onClick={() => input.current?.click()}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-gradient-to-r from-fuchsia-500 to-indigo-500 px-3.5 text-[13px] font-medium text-white shadow-sm shadow-fuchsia-500/25 hover:from-fuchsia-600 hover:to-indigo-600">
              <Upload size={14} /> Upload your resume
            </button>
            <Link to="/ats-resume" className="inline-flex h-8 items-center rounded-lg px-3 text-[13px] font-medium text-slate-700 hover:bg-slate-100">
              Make a tailored resume →
            </Link>
          </div>
        </div>
      </div>

      <div className="relative mx-auto grid max-w-5xl gap-3 px-6 pb-7 sm:grid-cols-3">
        {FEATURES.map(({ icon: Icon, title, tag, text, to }) => {
          const body = (
            <div className="h-full rounded-[11px] bg-surface p-4">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-fuchsia-500/15 to-indigo-500/15 text-violet-600 dark:text-violet-300">
                <Icon size={16} />
              </span>
              <h2 className="mt-3 text-sm font-semibold text-slate-900">{title}</h2>
              <p className="text-xs text-slate-500">{tag}</p>
              <p className="mt-2 text-[13px] leading-relaxed text-slate-600">{text}</p>
            </div>
          );
          const cls = "group block rounded-xl bg-gradient-to-br from-fuchsia-500/40 via-slate-200 to-indigo-500/40 p-px text-left transition hover:from-fuchsia-500/70 hover:to-indigo-500/70 hover:shadow-lg hover:shadow-violet-500/10";
          return to.startsWith("#")
            ? <a key={title} href={to} className={cls}>{body}</a>
            : <Link key={title} to={to} className={cls}>{body}</Link>;
        })}
      </div>
    </section>
  );
}
