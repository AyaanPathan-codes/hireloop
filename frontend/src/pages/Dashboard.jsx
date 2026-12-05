import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDownUp, BellRing, Check, ChevronRight, KanbanSquare, ListFilter, Plus, X } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { listApplications, relativeDay, updateApplication } from "../api/applications.js";
import { listTailors } from "../api/tailor.js";
import ApplicationDialog from "../components/ApplicationDialog.jsx";
import Avatar from "../components/Avatar.jsx";
import Board from "../components/Board.jsx";
import HomeIntro from "../components/HomeIntro.jsx";
import NewApplicationDialog from "../components/NewApplicationDialog.jsx";
import { useMissingInfo, useProfile } from "../hooks/useProfile.js";

const SORTS = {
  updated: { label: "Last updated", fn: null },
  follow: { label: "Follow-up date", fn: (a, b) => (a.follow_up_at ? new Date(a.follow_up_at) : Infinity) - (b.follow_up_at ? new Date(b.follow_up_at) : Infinity) },
  company: { label: "Company", fn: (a, b) => a.company.localeCompare(b.company) },
};

const greeting = () => {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
};

// New users: the three steps that get them to a tailored, tracked application.
function GetStarted({ profileDone, hasResume }) {
  const steps = [
    { done: profileDone, title: "Complete your profile", text: "Import your resume or fill it in once.", to: "/profile", cta: "Open profile" },
    { done: false, title: "Find a job", text: "Browse jobs, or paste one from LinkedIn or Naukri.", to: "/jobs", cta: "Browse jobs" },
    { done: hasResume, title: "Tailor and track", text: "Get a resume in the job's words, then track it here.", to: "/ats-resume", cta: "Make a resume" },
  ];
  return (
    <section className="mx-6 mb-5 grid gap-3 sm:grid-cols-3">
      {steps.map((s, i) => (
        <Link key={s.title} to={s.to} className="group rounded-xl border border-slate-200 p-4 transition hover:border-slate-300 hover:shadow-sm">
          <div className="flex items-center gap-2">
            <span className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold ${s.done ? "bg-emerald-100 text-emerald-700" : "bg-slate-100 text-slate-600"}`}>
              {s.done ? <Check size={13} strokeWidth={3} /> : i + 1}
            </span>
            <h3 className={`text-sm font-medium ${s.done ? "text-slate-400 line-through" : "text-slate-900"}`}>{s.title}</h3>
          </div>
          <p className="mt-2 text-[13px] text-slate-500">{s.text}</p>
          <span className="mt-3 inline-flex items-center text-[13px] font-medium text-indigo-600 group-hover:text-indigo-700">
            {s.cta} <ChevronRight size={14} />
          </span>
        </Link>
      ))}
    </section>
  );
}

function FollowUps({ apps, onOpen }) {
  const qc = useQueryClient();
  const done = useMutation({
    mutationFn: (a) => updateApplication(a.id, { follow_up_at: new Date(Date.now() + 7 * 86400000).toISOString() }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["applications"] }),
  });
  const upcoming = apps.filter((a) => a.follow_up_at && ["applied", "interview"].includes(a.status))
    .sort((a, b) => new Date(a.follow_up_at) - new Date(b.follow_up_at));
  if (!upcoming.length) {
    return (
      <div className="mx-6 rounded-xl border border-dashed border-slate-200 p-10 text-center">
        <BellRing size={20} className="mx-auto text-slate-300" />
        <p className="mt-2 text-sm font-medium text-slate-700">No follow-ups scheduled</p>
        <p className="mt-1 text-[13px] text-slate-500">Mark a job as applied and we'll remind you to follow up a week later.</p>
      </div>
    );
  }
  return (
    <ul className="mx-6 divide-y divide-slate-100 rounded-xl border border-slate-200">
      {upcoming.map((a) => (
        <li key={a.id} className="flex items-center gap-3 px-4 py-3">
          <Avatar name={a.company} size={32} />
          <button onClick={() => onOpen(a)} className="min-w-0 flex-1 text-left">
            <span className="block truncate text-sm font-medium text-slate-900 hover:underline">{a.title}</span>
            <span className="block truncate text-[13px] text-slate-500">{a.company}</span>
          </button>
          <span className={`hidden shrink-0 rounded-md px-2 py-0.5 text-xs font-medium sm:inline ${a.follow_up_due ? "bg-red-50 text-red-600" : "bg-slate-100 text-slate-600"}`}>
            {a.follow_up_due ? `Due ${relativeDay(a.follow_up_at)}` : `In ${relativeDay(a.follow_up_at).replace("in ", "")}`}
          </span>
          {a.follow_up_due && (
            <button onClick={() => done.mutate(a)} disabled={done.isPending}
              className="shrink-0 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50">
              Done, remind in a week
            </button>
          )}
        </li>
      ))}
    </ul>
  );
}

export default function Dashboard() {
  const profile = useProfile();
  const missing = useMissingInfo();
  const list = useQuery({ queryKey: ["applications"], queryFn: () => listApplications() });
  const resumes = useQuery({ queryKey: ["tailors", "all"], queryFn: () => listTailors() });
  const [tab, setTab] = useState("board");
  const [filter, setFilter] = useState("");
  const [filtering, setFiltering] = useState(false);
  const [sort, setSort] = useState("updated");
  const [open, setOpen] = useState(null);
  const [adding, setAdding] = useState(null); // stage for a new card

  const apps = list.data ?? [];
  const due = apps.filter((a) => a.follow_up_due).length;
  const shown = useMemo(() => {
    const q = filter.trim().toLowerCase();
    const rows = q ? apps.filter((a) => `${a.title} ${a.company} ${a.location ?? ""}`.toLowerCase().includes(q)) : apps;
    return SORTS[sort].fn ? [...rows].sort(SORTS[sort].fn) : rows;
  }, [apps, filter, sort]);
  const required = missing.data?.filter((m) => m.required) ?? [];
  const firstName = (profile.data?.full_name || "").split(" ")[0];
  const isNew = list.data && apps.length === 0;
  const tabClass = (on) => `-mb-px flex items-center gap-1.5 border-b-2 pb-2.5 text-sm ${on
    ? "border-indigo-600 font-medium text-slate-900" : "border-transparent text-slate-500 hover:text-slate-800"}`;
  const tool = "inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 text-[13px] font-medium text-slate-600 hover:bg-slate-50";

  return (
    <div className="min-w-0">
      <HomeIntro />
      <header id="board" className="scroll-mt-2 border-b border-slate-200 px-6 pt-5">
        <p className="text-xs text-slate-500">{greeting()}{firstName ? `, ${firstName}` : ""}</p>
        <h2 className="mt-0.5 text-base font-semibold text-slate-900">Your applications</h2>
        <nav className="mt-3 flex gap-5" aria-label="Views">
          <button onClick={() => setTab("board")} className={tabClass(tab === "board")}>
            <KanbanSquare size={15} /> Board
          </button>
          <button onClick={() => setTab("follow")} className={tabClass(tab === "follow")}>
            <BellRing size={15} /> Follow-ups
            {due > 0 && <span className="rounded-md bg-red-50 px-1.5 text-xs font-medium tabular-nums text-red-600">{due}</span>}
          </button>
        </nav>
      </header>

      <div className="flex flex-wrap items-center gap-2 px-6 py-4">
        <button onClick={() => setAdding("applied")}
          className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-ink px-3 text-[13px] font-medium text-on-ink hover:bg-ink/90">
          <Plus size={15} /> New application
        </button>
        {filtering || filter ? (
          <div className="relative">
            <ListFilter size={14} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input autoFocus value={filter} onChange={(e) => setFilter(e.target.value)} onBlur={() => setFiltering(false)}
              placeholder="Filter by company or title" aria-label="Filter applications"
              className="h-8 w-60 rounded-lg border border-slate-300 pl-8 pr-7 text-[13px] focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20" />
            {filter && (
              <button onMouseDown={(e) => e.preventDefault()} onClick={() => setFilter("")} aria-label="Clear filter"
                className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-slate-400 hover:text-slate-700"><X size={13} /></button>
            )}
          </div>
        ) : (
          <button onClick={() => setFiltering(true)} className={tool}><ListFilter size={14} /> Filter</button>
        )}
        <label className={`${tool} relative cursor-pointer`}>
          <ArrowDownUp size={14} />
          <span>{SORTS[sort].label}</span>
          <select value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort" className="absolute inset-0 cursor-pointer opacity-0">
            {Object.entries(SORTS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
          </select>
        </label>
        {apps.length > 0 && (
          <span className="ml-auto text-[13px] text-slate-400">
            {filter ? `${shown.length} of ${apps.length}` : `${apps.length} application${apps.length > 1 ? "s" : ""}`}
          </span>
        )}
      </div>

      {required.length > 0 && (
        <div className="mx-6 mb-4 flex flex-wrap items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-[13px] text-amber-900">
          <span className="font-medium">Finish your profile to make resumes:</span>
          <span className="text-amber-800">{required.map((m) => m.message).join(" ")}</span>
          <Link to="/profile" className="ml-auto inline-flex items-center font-medium text-amber-900 hover:underline">Open profile <ChevronRight size={14} /></Link>
        </div>
      )}
      {isNew && <GetStarted profileDone={missing.data && required.length === 0} hasResume={(resumes.data?.length ?? 0) > 0} />}

      {list.isError && <p className="px-6 text-sm text-red-600">{list.error.message}</p>}
      {list.isLoading && (
        <div className="flex gap-3 px-6">
          {[0, 1, 2, 3, 4].map((i) => <div key={i} className="h-72 w-[17.5rem] shrink-0 animate-pulse rounded-xl bg-slate-50" />)}
        </div>
      )}
      {list.data && tab === "board" && <Board apps={shown} onOpen={setOpen} onAdd={setAdding} />}
      {list.data && tab === "follow" && <FollowUps apps={shown} onOpen={setOpen} />}

      {open && <ApplicationDialog key={open.id} app={open} onClose={() => setOpen(null)} />}
      {adding && <NewApplicationDialog status={adding} onClose={() => setAdding(null)} />}
    </div>
  );
}
