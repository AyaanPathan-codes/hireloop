import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { getHealth } from "../api/auth.js";
import { useMe } from "../hooks/useMe.js";
import { useMissingInfo } from "../hooks/useProfile.js";

export default function Dashboard() {
  const me = useMe();
  const health = useQuery({ queryKey: ["health"], queryFn: getHealth });
  const missing = useMissingInfo();

  return (
    <main className="mx-auto max-w-3xl px-4 py-8">
      <h1 className="text-3xl font-medium text-slate-900">Hireloop</h1>
      <p className="mt-1 text-slate-500">Tailored resumes you can defend, for any job you find.</p>
      <p className="mt-4">Backend: {health.isLoading ? "checking..." : health.isError ? "not reachable" : "connected"}</p>
      <p className="mt-1">
        Logged in as:{" "}
        {me.isLoading ? "..." : me.isError ? `error (${me.error.message})` : me.data.email}
      </p>

      <section className="mt-6 rounded-lg border border-slate-200 p-5">
        <h2 className="text-lg font-medium text-slate-900">Complete your profile</h2>
        {missing.isLoading && <p className="mt-2 text-slate-500">Checking...</p>}
        {missing.isError && <p className="mt-2 text-red-600">{missing.error.message}</p>}
        {missing.data && missing.data.length === 0 && (
          <p className="mt-2 text-slate-600">Your profile is complete.</p>
        )}
        {missing.data && missing.data.length > 0 && (
          <ul className="mt-3 space-y-2">
            {missing.data.map((item) => (
              <li key={item.field} className="flex items-start gap-3 text-sm">
                <span
                  className={`mt-0.5 shrink-0 rounded px-1.5 py-0.5 text-xs font-medium ${
                    item.required ? "bg-red-50 text-red-600" : "bg-slate-100 text-slate-500"
                  }`}
                >
                  {item.required ? "Required" : "Suggested"}
                </span>
                <span className="text-slate-700">{item.message}</span>
              </li>
            ))}
          </ul>
        )}
        <Link to="/profile" className="mt-4 inline-block text-sm font-medium text-indigo-600 hover:text-indigo-700">
          Go to profile →
        </Link>
      </section>
    </main>
  );
}
