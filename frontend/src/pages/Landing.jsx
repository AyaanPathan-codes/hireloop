import {
  ArrowRight, BellRing, Check, ClipboardPaste, FileCheck2, Gauge, KanbanSquare, MessageSquareText, Moon,
  ShieldCheck, Sparkles, Sun, UserCheck,
} from "lucide-react";
import { Link } from "react-router-dom";
import { BRAND } from "../brand.js";
import { Logo } from "../components/Brand.jsx";
import { btn } from "../components/ui.jsx";
import { useTheme } from "../theme.js";

const FEATURES = [
  [Sparkles, "Tailored to each job", "Paste a job and get a 1-2 page resume in its exact words: its skill names, your best bullets for it first."],
  [Gauge, "ATS check with fixes", "Nine checks recruiters' systems care about. Every lost point says why and which of your lines to change."],
  [UserCheck, "Asks before it adds", "A skill you don't list is never added on its own. We ask, and you say where you used it."],
  [ClipboardPaste, "Any job, from anywhere", "Paste a link or the text from LinkedIn, Naukri or a careers page, or browse jobs in India."],
  [KanbanSquare, "Every application, one board", "Saved, applied, interview, offer. Drag cards along and see what's waiting on you."],
  [MessageSquareText, "Referral messages", "A short, honest note to ask for a referral, written from your real skills. Edit it and send."],
];

const STEPS = [
  ["Add your resume", "Upload it once, or fill in your profile. You check everything before it's saved."],
  ["Paste a job", "We read the skills it asks for and show how well you match."],
  ["Download and apply", "Get the tailored PDF, apply, and track it. We remind you to follow up."],
];

const FAQ = [
  ["Will it add skills I don't have?", "No. Rewrites keep your facts, and a skill that isn't on your resume is only added if you confirm it and say where you used it."],
  ["Is it free?", "You can start for free, with tailored resumes included every month."],
  ["Who can see my resume?", "Only you. We don't share it, sell it or show it to employers."],
  ["Does it work for freshers?", "It's built for students and freshers: projects, internships and coursework count, and jobs are labelled fresher-friendly or not."],
];

function ThemeButton() {
  const [theme, setTheme] = useTheme();
  const dark = document.documentElement.classList.contains("dark");
  return (
    <button onClick={() => setTheme(dark ? "light" : "dark")} aria-label={dark ? "Light theme" : "Dark theme"}
      title={theme === "system" ? "Theme: follows your device" : `Theme: ${theme}`}
      className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900">
      {dark ? <Sun size={17} /> : <Moon size={17} />}
    </button>
  );
}

// A small, true-to-life picture of the app: a score, the job's keywords, a tracked application.
function Preview() {
  return (
    <div className="relative mx-auto mt-14 max-w-4xl animate-fade-up" style={{ animationDelay: "200ms" }}>
      <div aria-hidden="true" className="absolute -inset-x-10 -top-10 bottom-0 rounded-[3rem] bg-gradient-to-b from-violet-500/15 to-transparent blur-2xl" />
      <div className="relative rounded-2xl border border-slate-200 bg-surface p-3 shadow-2xl shadow-violet-900/10">
        <div className="flex items-center gap-1.5 border-b border-slate-100 px-2 pb-2.5">
          {["bg-red-400", "bg-amber-400", "bg-emerald-400"].map((c) => <span key={c} className={`h-2.5 w-2.5 rounded-full ${c}`} />)}
          <span className="ml-3 rounded-md bg-slate-100 px-2 py-0.5 text-[11px] text-slate-500">{BRAND.domain}/resume</span>
        </div>
        <div className="grid gap-3 p-3 sm:grid-cols-[1fr_1.3fr]">
          <div className="rounded-xl border border-slate-200 p-4">
            <p className="text-xs font-medium text-slate-500">ATS score · Backend Developer</p>
            <div className="mt-3 flex items-center gap-4">
              <svg viewBox="0 0 64 64" className="h-20 w-20 -rotate-90">
                <circle cx="32" cy="32" r="26" fill="none" strokeWidth="6" className="stroke-slate-100" />
                <circle cx="32" cy="32" r="26" fill="none" stroke="#10b981" strokeWidth="6" strokeLinecap="round" strokeDasharray="163" strokeDashoffset="24" />
              </svg>
              <div>
                <p className="text-3xl font-semibold tabular-nums text-slate-900">85</p>
                <p className="text-xs font-medium text-emerald-600">+17 after tailoring</p>
              </div>
            </div>
            <div className="mt-4 space-y-2">
              {[["Job keywords", 92], ["Action verbs", 100], ["Measurable impact", 80]].map(([n, v], i) => (
                <div key={n}>
                  <div className="flex justify-between text-[11px] text-slate-500"><span>{n}</span><span>{v}%</span></div>
                  <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full origin-left animate-grow rounded-full bg-emerald-500" style={{ width: `${v}%`, animationDelay: `${400 + i * 120}ms` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
          <div className="space-y-3">
            <div className="rounded-xl border border-slate-200 p-4">
              <p className="text-xs font-medium text-slate-500">Job keywords</p>
              <div className="mt-2 flex flex-wrap gap-1.5 text-xs">
                {["Java", "Spring Boot", "PostgreSQL", "REST APIs", "Redis"].map((k, i) => (
                  <span key={k} className="inline-flex animate-pop items-center gap-1 rounded-md bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700" style={{ animationDelay: `${500 + i * 60}ms` }}>
                    <Check size={11} /> {k}
                  </span>
                ))}
                <span className="rounded-md border border-dashed border-slate-300 px-2 py-0.5 text-slate-500">Kubernetes</span>
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 p-4">
              <p className="text-xs font-medium text-slate-500">Rewritten, same facts</p>
              <p className="mt-2 text-[13px] text-slate-400 line-through decoration-slate-300">Worked on caching for the URL service</p>
              <p className="mt-1 text-[13px] text-slate-800">Reduced redirect latency from 120 ms to 35 ms with Redis caching</p>
            </div>
            <div className="flex items-center gap-3 rounded-xl border border-slate-200 p-3">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-50 text-violet-700"><BellRing size={15} /></span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-[13px] font-medium text-slate-800">Software Engineer I · Applied</p>
                <p className="text-xs text-slate-500">Follow up in 3 days</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export function PublicFooter() {
  return (
    <footer className="border-t border-slate-200">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-3 px-6 py-8 text-[13px] text-slate-500">
        <Logo size={22} textClass="text-[15px]" />
        <span>© {new Date().getFullYear()} {BRAND.name}</span>
        <nav className="ml-auto flex gap-5">
          <Link to="/privacy" className="hover:text-slate-900">Privacy policy</Link>
          <a href={`mailto:${BRAND.supportEmail}`} className="hover:text-slate-900">{BRAND.supportEmail}</a>
          <Link to="/login" className="hover:text-slate-900">Sign in</Link>
        </nav>
      </div>
    </footer>
  );
}

export function PublicNav() {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/70 bg-surface/80 backdrop-blur-md">
      <div className="mx-auto flex h-14 max-w-6xl items-center gap-6 px-6">
        <Link to="/"><Logo size={26} /></Link>
        <nav className="hidden gap-5 text-[13px] text-slate-600 md:flex">
          <a href="/#features" className="hover:text-slate-900">Features</a>
          <a href="/#how" className="hover:text-slate-900">How it works</a>
          <a href="/#faq" className="hover:text-slate-900">FAQ</a>
        </nav>
        <div className="ml-auto flex items-center gap-1.5">
          <ThemeButton />
          <Link to="/login" className={`${btn.ghost} hidden sm:inline-flex`}>Sign in</Link>
          <Link to="/login" state={{ mode: "signup" }} className={btn.primary}>Get started</Link>
        </div>
      </div>
    </header>
  );
}

// The public home page at "/" for people who aren't signed in (Google's consent screen links here).
export default function Landing() {
  return (
    <div className="min-h-screen bg-surface font-sans text-slate-800">
      <PublicNav />

      <section className="relative overflow-hidden px-6 pb-20 pt-16 sm:pt-24">
        <div aria-hidden="true" className="pointer-events-none absolute inset-0"
          style={{ backgroundImage: "linear-gradient(var(--color-slate-200) 1px, transparent 1px), linear-gradient(90deg, var(--color-slate-200) 1px, transparent 1px)",
            backgroundSize: "56px 56px", maskImage: "radial-gradient(ellipse 70% 60% at 50% 0%, black 20%, transparent 100%)",
            WebkitMaskImage: "radial-gradient(ellipse 70% 60% at 50% 0%, black 20%, transparent 100%)", opacity: 0.6 }} />
        <div aria-hidden="true" className="pointer-events-none absolute left-1/2 top-0 h-80 w-[40rem] -translate-x-1/2 rounded-full bg-fuchsia-500/15 blur-3xl" />
        <div className="relative mx-auto max-w-3xl text-center">
          <span className="inline-flex animate-fade-up items-center gap-1.5 rounded-full border border-slate-300 bg-surface/70 px-3 py-1 text-xs font-medium text-slate-700 backdrop-blur">
            <ShieldCheck size={13} className="text-violet-600" /> Honest AI: it never invents experience
          </span>
          <h1 className="mt-5 animate-fade-up text-4xl font-semibold tracking-tight text-slate-900 sm:text-6xl" style={{ animationDelay: "60ms" }}>
            Get a resume <span className="bg-gradient-to-r from-fuchsia-500 via-violet-500 to-indigo-500 bg-clip-text text-transparent">tailored</span><br className="hidden sm:block" /> to every job.
          </h1>
          <p className="mx-auto mt-5 max-w-xl animate-fade-up text-base text-slate-500" style={{ animationDelay: "120ms" }}>
            Paste a job and {BRAND.name} rewrites your resume in its words, checks it like an ATS would, and tracks
            every application. Built for students and freshers in India.
          </p>
          <div className="mt-8 flex animate-fade-up flex-wrap justify-center gap-2" style={{ animationDelay: "180ms" }}>
            <Link to="/login" state={{ mode: "signup" }} className={`${btn.ai} h-11 px-5 text-sm`}>
              Tailor my resume, free <ArrowRight size={16} />
            </Link>
            <a href="#how" className={`${btn.outline} h-11 px-5 text-sm`}>See how it works</a>
          </div>
        </div>
        <Preview />
      </section>

      <section id="features" className="scroll-mt-16 border-t border-slate-200 bg-slate-50 px-6 py-20">
        <div className="mx-auto max-w-6xl">
          <p className="text-xs font-semibold uppercase tracking-wider text-violet-600">Features</p>
          <h2 className="mt-2 max-w-xl text-3xl font-semibold tracking-tight text-slate-900">Everything between “found a job” and “got the interview”.</h2>
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(([Icon, title, text]) => (
              <div key={title} className="group rounded-2xl border border-slate-200 bg-surface p-5 transition duration-200 hover:-translate-y-0.5 hover:border-violet-200 hover:shadow-lg hover:shadow-violet-900/5">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-50 text-violet-700 transition group-hover:scale-110"><Icon size={19} /></span>
                <h3 className="mt-4 text-sm font-semibold text-slate-900">{title}</h3>
                <p className="mt-1.5 text-[13px] leading-relaxed text-slate-500">{text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="how" className="scroll-mt-16 px-6 py-20">
        <div className="mx-auto max-w-6xl">
          <p className="text-xs font-semibold uppercase tracking-wider text-violet-600">How it works</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900">Three steps, a few minutes.</h2>
          <ol className="mt-10 grid gap-4 md:grid-cols-3">
            {STEPS.map(([title, text], i) => (
              <li key={title} className="relative rounded-2xl border border-slate-200 p-6">
                <span className="text-4xl font-semibold tabular-nums text-slate-200">0{i + 1}</span>
                <h3 className="mt-3 text-sm font-semibold text-slate-900">{title}</h3>
                <p className="mt-1.5 text-[13px] leading-relaxed text-slate-500">{text}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="px-6 pb-20">
        <div className="relative mx-auto max-w-6xl overflow-hidden rounded-3xl bg-[#0b0d14] px-8 py-12 text-white sm:px-12">
          <div aria-hidden="true" className="pointer-events-none absolute -right-20 -top-20 h-80 w-80 rounded-full bg-fuchsia-600/30 blur-[80px]" />
          <div className="relative grid items-center gap-8 md:grid-cols-[1.4fr_1fr]">
            <div>
              <FileCheck2 size={26} className="text-violet-400" />
              <h2 className="mt-4 text-2xl font-semibold tracking-tight sm:text-3xl">Better words, never new facts.</h2>
              <p className="mt-3 max-w-lg text-sm leading-relaxed text-white/60">
                Every rewrite is checked by code: if it adds a number, a claim or a skill that isn't yours,
                we throw it away and keep your original line. You see every change before you download.
              </p>
            </div>
            <ul className="space-y-2.5 text-sm text-white/80">
              {["No invented jobs, dates or numbers", "Skills added only with your OK", "Your resume is private to you"].map((t) => (
                <li key={t} className="flex items-center gap-2.5">
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-violet-500/25 text-violet-300"><Check size={12} /></span>{t}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      <section id="faq" className="scroll-mt-16 border-t border-slate-200 px-6 py-20">
        <div className="mx-auto max-w-3xl">
          <h2 className="text-center text-3xl font-semibold tracking-tight text-slate-900">Questions</h2>
          <div className="mt-8 divide-y divide-slate-200 rounded-2xl border border-slate-200">
            {FAQ.map(([q, a]) => (
              <details key={q} className="group px-5 py-4 [&_summary::-webkit-details-marker]:hidden">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 text-sm font-medium text-slate-900">
                  {q}<span className="text-lg leading-none text-slate-400 transition group-open:rotate-45">+</span>
                </summary>
                <p className="mt-2 animate-fade-in text-[13px] leading-relaxed text-slate-500">{a}</p>
              </details>
            ))}
          </div>
          <div className="mt-12 text-center">
            <Link to="/login" state={{ mode: "signup" }} className={`${btn.ai} h-11 px-6 text-sm`}>
              Get started free <ArrowRight size={16} />
            </Link>
          </div>
        </div>
      </section>

      <PublicFooter />
    </div>
  );
}
