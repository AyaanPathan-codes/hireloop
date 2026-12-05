import { useQuery } from "@tanstack/react-query";
import {
  Briefcase, ClipboardPaste, FileStack, Gauge, Home, LogOut, Menu, Monitor, Moon, PanelLeftClose, PanelLeftOpen,
  Search, Sparkles, Sun, Upload, User, X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { listApplications } from "../api/applications.js";
import { signOut } from "../auth/AuthProvider.jsx";
import { useMe } from "../hooks/useMe.js";
import { useProfile } from "../hooks/useProfile.js";
import { useTheme } from "../theme.js";
import Avatar from "./Avatar.jsx";
import { Logo } from "./Brand.jsx";

const GROUPS = [
  { items: [{ to: "/", label: "Home", icon: Home, end: true, badge: "due" }] },
  { title: "Find jobs", items: [
    { to: "/jobs", label: "Jobs", icon: Briefcase, end: true },
    { to: "/jobs/new", label: "Add a job", icon: ClipboardPaste },
  ] },
  { title: "Resumes", items: [
    { to: "/ats-resume", label: "ATS resume", icon: Sparkles },
    { to: "/resumes", label: "My resumes", icon: FileStack },
    { to: "/ats", label: "ATS check", icon: Gauge },
  ] },
  { title: "You", items: [
    { to: "/profile", label: "Profile", icon: User },
    { to: "/resume", label: "Import resume", icon: Upload },
  ] },
];

const isMac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform);

function Sidebar({ collapsed, onToggle, onNavigate }) {
  const me = useMe();
  const profile = useProfile();
  const apps = useQuery({ queryKey: ["applications"], queryFn: () => listApplications(), staleTime: 60_000 });
  const due = apps.data?.filter((a) => a.follow_up_due).length ?? 0;
  const name = profile.data?.full_name || me.data?.email || "";
  const navigate = useNavigate();
  const search = useRef(null);
  const [q, setQ] = useState("");

  useEffect(() => {  // Ctrl/Cmd+K focuses search
    const onKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); search.current?.focus(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const item = ({ isActive }) =>
    `group flex h-9 items-center gap-2.5 rounded-lg text-sm transition-colors ${collapsed ? "justify-center px-0" : "px-2.5"} ${
      isActive ? "bg-surface font-medium text-slate-900 shadow-sm ring-1 ring-slate-200/70" : "text-slate-600 hover:bg-slate-200/50 hover:text-slate-900"}`;

  return (
    <div className="flex h-full flex-col">
      <NavLink to="/" onClick={onNavigate} className={`mb-3 flex items-center rounded-lg px-2 py-1.5 ${collapsed ? "justify-center px-0" : ""}`} title="GetTailrd home">
        <Logo size={collapsed ? 26 : 24} iconOnly={collapsed} />
      </NavLink>
      <div className={`flex items-center ${collapsed ? "justify-center" : "justify-between gap-2"} px-1`}>
        <NavLink to="/profile" onClick={onNavigate} className="flex min-w-0 items-center gap-2.5 rounded-lg p-1 hover:bg-slate-200/50" title={name}>
          <Avatar name={name} size={30} />
          {!collapsed && (
            <span className="min-w-0">
              <span className="block truncate text-sm font-medium text-slate-900">{profile.data?.full_name || "Your profile"}</span>
              <span className="block truncate text-xs text-slate-500">{me.data?.email}</span>
            </span>
          )}
        </NavLink>
        {!collapsed && onToggle && (
          <button onClick={onToggle} aria-label="Collapse sidebar" className="hidden rounded-md p-1.5 text-slate-400 hover:bg-slate-200/60 hover:text-slate-700 md:block">
            <PanelLeftClose size={17} />
          </button>
        )}
      </div>

      {collapsed ? (
        <button onClick={onToggle} aria-label="Expand sidebar" className="mx-auto mt-4 rounded-md p-2 text-slate-400 hover:bg-slate-200/60 hover:text-slate-700">
          <PanelLeftOpen size={17} />
        </button>
      ) : (
        <form className="relative mt-4" onSubmit={(e) => {
          e.preventDefault();
          navigate(`/jobs${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ""}`);
          onNavigate?.();
        }}>
          <Search size={15} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
          <input ref={search} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search jobs..." aria-label="Search jobs"
            className="h-9 w-full rounded-lg bg-slate-200/50 pl-8 pr-12 text-sm text-slate-800 placeholder:text-slate-400 focus:bg-surface focus:outline-none focus:ring-2 focus:ring-indigo-500/30" />
          <kbd className="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 rounded border border-slate-200 bg-surface px-1.5 font-sans text-[10px] font-medium text-slate-400">
            {isMac ? "⌘K" : "Ctrl K"}
          </kbd>
        </form>
      )}

      <nav className="mt-4 flex-1 space-y-5 overflow-y-auto">
        {GROUPS.map((g, i) => (
          <div key={i}>
            {g.title && !collapsed && <p className="mb-1 px-2.5 text-xs font-medium text-slate-400">{g.title}</p>}
            {g.title && collapsed && <div className="mx-3 mb-2 border-t border-slate-200" />}
            <ul className="space-y-0.5">
              {g.items.map(({ to, label, icon: Icon, end, badge }) => (
                <li key={to}>
                  <NavLink to={to} end={end} onClick={onNavigate} className={item} title={collapsed ? label : undefined}>
                    <span className="relative">
                      <Icon size={17} strokeWidth={1.75} className="shrink-0" />
                      {collapsed && badge && due > 0 && <span className="absolute -right-1 -top-1 h-2 w-2 rounded-full bg-amber-500" />}
                    </span>
                    {!collapsed && <span className="flex-1 truncate">{label}</span>}
                    {!collapsed && badge && due > 0 && (
                      <span className="rounded-md bg-amber-100 px-1.5 text-xs font-medium tabular-nums text-amber-800" title={`${due} follow-up${due > 1 ? "s" : ""} due`}>{due}</span>
                    )}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>

      <ThemeSwitch collapsed={collapsed} />
      <button onClick={signOut} title={collapsed ? "Log out" : undefined}
        className={`mt-2 flex h-9 items-center gap-2.5 rounded-lg text-sm text-slate-600 hover:bg-slate-200/50 hover:text-slate-900 ${collapsed ? "justify-center" : "px-2.5"}`}>
        <LogOut size={17} strokeWidth={1.75} />
        {!collapsed && "Log out"}
      </button>
    </div>
  );
}

const THEMES = [["light", Sun, "Light"], ["system", Monitor, "System"], ["dark", Moon, "Dark"]];

function ThemeSwitch({ collapsed }) {
  const [theme, setTheme] = useTheme();
  if (collapsed) {  // one button that cycles
    const i = THEMES.findIndex(([k]) => k === theme);
    const [, Icon, label] = THEMES[i];
    return (
      <button onClick={() => setTheme(THEMES[(i + 1) % 3][0])} title={`Theme: ${label}`} aria-label={`Theme: ${label}`}
        className="mt-2 flex h-9 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-200/50 hover:text-slate-900">
        <Icon size={17} strokeWidth={1.75} />
      </button>
    );
  }
  return (
    <div className="mt-2 grid grid-cols-3 gap-0.5 rounded-lg bg-slate-200/50 p-0.5" role="radiogroup" aria-label="Theme">
      {THEMES.map(([k, Icon, label]) => (
        <button key={k} role="radio" aria-checked={theme === k} onClick={() => setTheme(k)} title={label}
          className={`flex h-7 items-center justify-center gap-1.5 rounded-md text-xs ${theme === k
            ? "bg-surface font-medium text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800"}`}>
          <Icon size={13} /> {label}
        </button>
      ))}
    </div>
  );
}

export default function Layout() {
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("sidebar") === "collapsed");
  const [drawer, setDrawer] = useState(false);
  const location = useLocation();
  useEffect(() => setDrawer(false), [location.pathname]);
  const toggle = () => {
    localStorage.setItem("sidebar", collapsed ? "open" : "collapsed");
    setCollapsed(!collapsed);
  };

  return (
    <div className="min-h-screen bg-canvas font-sans text-slate-800 md:flex md:h-screen">
      {/* phones: top bar + drawer */}
      <header className="sticky top-0 z-30 flex items-center gap-2 border-b border-slate-200 bg-surface px-3 py-2 md:hidden">
        <button onClick={() => setDrawer(true)} aria-label="Open menu" className="rounded-md p-2 text-slate-600 hover:bg-slate-100"><Menu size={20} /></button>
        <Logo size={24} />
      </header>
      {drawer && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-black/40" onClick={() => setDrawer(false)} />
          <aside className="absolute inset-y-0 left-0 w-72 bg-slate-100 p-3 shadow-xl">
            <button onClick={() => setDrawer(false)} aria-label="Close menu" className="absolute right-3 top-3 rounded-md p-1.5 text-slate-500 hover:bg-slate-200"><X size={18} /></button>
            <Sidebar collapsed={false} onNavigate={() => setDrawer(false)} />
          </aside>
        </div>
      )}

      <aside className={`hidden shrink-0 p-3 pr-2 transition-[width] md:block ${collapsed ? "w-[4.25rem]" : "w-64"}`}>
        <Sidebar collapsed={collapsed} onToggle={toggle} />
      </aside>
      <div className="min-w-0 flex-1 md:py-2 md:pr-2">
        <div className="min-h-[calc(100vh-3.5rem)] bg-surface md:h-full md:min-h-0 md:overflow-y-auto md:rounded-xl md:border md:border-slate-200/80 md:shadow-sm">
          <div key={location.pathname} className="animate-fade-in"><Outlet /></div>
        </div>
      </div>
    </div>
  );
}
