import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, ChevronDown, FileStack, FileUser, ScanSearch, Sparkles, Wand2 } from "lucide-react";
import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { getProfile } from "../api/profile.js";
import { getQuota, listSources, quickTailor } from "../api/tailor.js";
import { Composer, Page, Segmented, field } from "../components/ui.jsx";

const HOW = [
  [ScanSearch, "Reads the job", "Pulls out every skill it asks for, in its exact words."],
  [Wand2, "Rewrites, honestly", "Stronger verbs and results first. Nothing you haven't done is added."],
  [FileStack, "Fits the page", "One clean column ATS can read, cut to 1 or 2 pages."],
];

// Make an ATS-friendly resume in one step: for a pasted job description, or in general.
export default function AtsResume() {
  const location = useLocation();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [target, setTarget] = useState("job"); // job | general
  const [jd, setJd] = useState(location.state?.jd ?? "");
  const [title, setTitle] = useState("");
  const [company, setCompany] = useState("");
  const [source, setSource] = useState("profile"); // profile | new | "resume:<id>" | "upload:<id>"
  const [file, setFile] = useState(null);
  const [pages, setPages] = useState(null); // null: follow the recommendation

  const profile = useQuery({ queryKey: ["profile"], queryFn: getProfile });
  const saved = useQuery({ queryKey: ["tailor-sources"], queryFn: listSources });
  const quota = useQuery({ queryKey: ["tailor-quota"], queryFn: getQuota });

  const years = Number(profile.data?.years_experience ?? 0);
  const rec = years >= 2 ? 2 : 1;
  const chosen = pages ?? rec;

  const start = useMutation({
    mutationFn: () => quickTailor({
      jobDescription: target === "job" ? jd : "", jobTitle: title, company,
      source: source !== "profile" && source !== "new" ? source : null,
      file: source === "new" ? file : null, pages: chosen,
    }),
    onSuccess: (t) => {
      ["tailor-quota", "tailors", "tailor-sources", "jobs"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
      navigate(`/tailor/${t.id}`);
    },
  });

  const left = quota.data?.left;
  const jdOk = target === "general" || jd.trim().length >= 50;
  const canRun = jdOk && (source !== "new" || file) && left !== 0;
  const missing = start.error?.code === "PROFILE_INCOMPLETE" ? start.error.details?.missing ?? [] : [];
  const attach = (f) => { setFile(f); setSource("new"); };
  const sourceName = source === "profile" ? "My profile"
    : source === "new" ? (file?.name ?? "Upload a file") : saved.data?.find((s) => s.id === source)?.name ?? "Saved resume";

  return (
    <Page icon={Sparkles} title="ATS resume" width="max-w-3xl"
      subtitle="Paste any job and get a resume in its words, or make a clean general one."
      actions={quota.data && (
        <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${left === 0 ? "bg-red-50 text-red-700" : "bg-slate-100 text-slate-600"}`}>
          {left === 0 ? "No free resumes left this month" : `${left} of ${quota.data.limit} free this month`}
        </span>
      )}>
      <div className="pt-2 text-center">
        <h2 className="bg-gradient-to-r from-fuchsia-500 via-violet-500 to-indigo-500 bg-clip-text text-2xl font-semibold tracking-tight text-transparent">
          {target === "job" ? "Which job is it for?" : "A resume ready for any job"}
        </h2>
        <p className="mt-1 text-[13px] text-slate-500">
          {target === "job" ? "Paste the job description from LinkedIn, Naukri or a careers page."
            : `A clean resume for ${profile.data?.headline ? `"${profile.data.headline}"` : "the role in your headline"}: standard skill names, strong verbs, best bullets first.`}
        </p>
        <div className="mt-4"><Segmented value={target} onChange={setTarget} options={[["job", "For a job"], ["general", "General"]]} /></div>
      </div>

      <div className="mt-5">
        <Composer
          value={jd} onChange={target === "job" ? setJd : undefined} rows={7} maxLength={20000} autoFocus
          placeholder="Paste the full job description…"
          files={source === "new" && file ? [{ name: file.name, note: "Used for this resume only", onRemove: () => { setFile(null); setSource("profile"); } }] : []}
          onFile={attach}
          tools={
            <>
              <label className="relative flex h-8 cursor-pointer items-center gap-1.5 rounded-lg px-2 text-[13px] text-slate-600 transition hover:bg-slate-100 hover:text-slate-900" title="Resume to start from">
                <FileUser size={16} strokeWidth={1.75} />
                <span className="max-w-[9rem] truncate">{sourceName}</span>
                <ChevronDown size={13} className="text-slate-400" />
                <select value={source} onChange={(e) => setSource(e.target.value)} aria-label="Resume to start from"
                  className="absolute inset-0 cursor-pointer opacity-0">
                  <option value="profile">My profile</option>
                  {saved.data?.length > 0 && (
                    <optgroup label="Your resumes">
                      {saved.data.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name} · {new Date(s.created_at).toLocaleDateString("en-IN", { day: "numeric", month: "short" })}
                        </option>
                      ))}
                    </optgroup>
                  )}
                  <option value="new">Upload a new resume…</option>
                </select>
              </label>
              <span className="mx-1 h-4 w-px bg-slate-200" />
              <Segmented size="sm" value={chosen} onChange={setPages}
                options={[1, 2].map((n) => [n, <span key={n}>{n} page{n > 1 ? "s" : ""}{n === rec && <span className="ml-0.5 text-amber-500">★</span>}</span>])} />
            </>
          }
          hint={left === 0 ? "" : start.isPending ? "Starting…" : "Takes about 30 seconds"}
          onSubmit={() => canRun && start.mutate()} canSubmit={canRun} pending={start.isPending}
          submitLabel={target === "job" ? "Make my resume for this job" : "Make my ATS-friendly resume"}>
          {target === "general" && (
            <p className="px-4 pt-4 text-sm text-slate-500">
              No job needed. Pick what to start from and the length, then press the arrow.
            </p>
          )}
          {target === "job" && (
            <div className="grid gap-2 px-3 pb-1 sm:grid-cols-2">
              <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={300} placeholder="Job title (optional)"
                className={`${field} h-8 border-slate-200 bg-slate-50 py-1 text-[13px]`} />
              <div className="relative">
                <Building2 size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
                <input value={company} onChange={(e) => setCompany(e.target.value)} maxLength={200} placeholder="Company (optional)"
                  className={`${field} h-8 border-slate-200 bg-slate-50 py-1 pl-7 text-[13px]`} />
              </div>
            </div>
          )}
        </Composer>
        <p className="mt-2 text-center text-xs text-slate-400">
          ★ {rec === 2 ? `2 pages: you have ${years}+ years of experience.` : "1 page: best for freshers and juniors."}
          {target === "job" && " For a mid or senior job, 2 pages is fine too."}
          {source === "new" && !file && <span className="text-amber-700"> Attach your resume with the clip.</span>}
        </p>
        {target === "job" && jd.trim().length > 0 && jd.trim().length < 50 && (
          <p className="mt-1 text-center text-xs text-amber-700">Paste the whole job description.</p>
        )}
        {start.isError && !missing.length && <p className="mt-2 text-center text-sm text-red-600">{start.error.message}</p>}
        {missing.length > 0 && (
          <div className="mt-3 animate-fade-up rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
            <p className="font-medium">Add these to your profile first, or attach a resume file:</p>
            <ul className="mt-1 list-disc pl-5">{missing.map((m) => <li key={m.field + m.message}>{m.message}</li>)}</ul>
            <Link to="/profile" className="mt-1 inline-block font-medium text-indigo-700 hover:underline">Open profile →</Link>
          </div>
        )}
      </div>

      <div className="mt-10 grid gap-3 sm:grid-cols-3">
        {HOW.map(([Icon, t, d], i) => (
          <div key={t} className="relative animate-fade-up rounded-xl border border-slate-200 p-3.5" style={{ animationDelay: `${100 + i * 60}ms` }}>
            <span className="absolute right-3 top-3 text-xs font-semibold tabular-nums text-slate-300">0{i + 1}</span>
            <Icon size={16} className="text-violet-500" />
            <p className="mt-2 text-[13px] font-medium text-slate-800">{t}</p>
            <p className="mt-0.5 text-xs text-slate-500">{d}</p>
          </div>
        ))}
      </div>
    </Page>
  );
}
