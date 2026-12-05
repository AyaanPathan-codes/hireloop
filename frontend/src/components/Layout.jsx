import { useQuery } from "@tanstack/react-query";
import { NavLink, Outlet } from "react-router-dom";
import { listApplications } from "../api/applications.js";
import { signOut } from "../auth/AuthProvider.jsx";

const linkClass = ({ isActive }) =>
  `rounded-md px-3 py-1.5 text-sm font-medium ${
    isActive ? "bg-indigo-50 text-indigo-700" : "text-slate-600 hover:text-slate-900"
  }`;

export default function Layout() {
  const apps = useQuery({ queryKey: ["applications"], queryFn: () => listApplications(), staleTime: 60_000 });
  const due = apps.data?.filter((a) => a.follow_up_due).length ?? 0;
  return (
    <div className="min-h-screen bg-white font-sans text-slate-800">
      <nav className="border-b border-slate-200">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-2 gap-y-2 px-4 py-3">
          <NavLink to="/" className="text-lg font-semibold text-slate-900">
            Hireloop
          </NavLink>
          <NavLink to="/" end className={linkClass}>
            Home
          </NavLink>
          <NavLink to="/profile" className={linkClass}>
            Profile
          </NavLink>
          <NavLink to="/jobs" className={linkClass}>
            Jobs
          </NavLink>
          <NavLink to="/tracker" className={linkClass}>
            Tracker
            {due > 0 && (
              <span className="ml-1.5 rounded-full bg-amber-500 px-1.5 py-0.5 text-[10px] font-semibold text-white" title={`${due} follow-up${due > 1 ? "s" : ""} due`}>
                {due}
              </span>
            )}
          </NavLink>
          <NavLink to="/ats-resume" className={linkClass}>
            ATS resume
          </NavLink>
          <NavLink to="/resumes" className={linkClass}>
            My resumes
          </NavLink>
          <NavLink to="/ats" className={linkClass}>
            ATS check
          </NavLink>
          <NavLink to="/resume" className={linkClass}>
            Import resume
          </NavLink>
          <button
            onClick={signOut}
            className="ml-auto rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Log out
          </button>
        </div>
      </nav>
      <Outlet />
    </div>
  );
}
