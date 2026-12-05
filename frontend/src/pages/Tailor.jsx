import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { deleteTailor, downloadLink, getTailor, rebuildTailor } from "../api/tailor.js";
import { addApplication, markApplied } from "../api/applications.js";
import { AtsChecks, AtsRing } from "../components/AtsMeter.jsx";
import { FileText, Loader2 } from "lucide-react";
import { Page } from "../components/ui.jsx";

export default function Tailor() {
  const { id } = useParams();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const t = useQuery({
    queryKey: ["tailor", id],
    queryFn: () => getTailor(id),
    refetchInterval: (q) => (q.state.data?.status === "building" ? 1500 : false),
  });
  const d = t.data;

  // A fresh preview link after every finished build (links expire after 10 minutes).
  const builds = useRef(0);
  const last = useRef(null);
  if (d && d.status !== last.current) {
    if (d.status === "ready") builds.current += 1;
    last.current = d.status;
  }
  const preview = useQuery({
    queryKey: ["tailor-preview", id, builds.current],
    queryFn: () => downloadLink(id, "pdf", true),
    enabled: d?.status === "ready",
    staleTime: 8 * 60 * 1000,
  });

  const [restore, setRestore] = useState([]);
  useEffect(() => setRestore([]), [d?.cut?.length]);
  const rebuild = useMutation({
    mutationFn: (body) => rebuildTailor(id, body),
    onSuccess: (next) => {
      qc.invalidateQueries({ queryKey: ["tailor-quota"] });
      qc.invalidateQueries({ queryKey: ["tailors"] });
      if (next.id !== id) navigate(`/tailor/${next.id}`);
      else qc.setQueryData(["tailor", id], next);
    },
  });
  const [sureDelete, setSureDelete] = useState(false);
  const appliedWith = useMutation({  // track the job as applied, with this resume attached
    mutationFn: async () => {
      const a = await addApplication({ job_id: d.job_id });
      return markApplied(a.id, id);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["applications"] }),
  });
  const remove = useMutation({
    mutationFn: () => deleteTailor(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["tailors"] });
      navigate("/resumes");
    },
  });
  const download = async (format) => {
    const { url } = await downloadLink(id, format);
    window.location.assign(url);
  };

  if (t.isError) return <Page icon={FileText} title="Resume" back={{ to: "/resumes", label: "My resumes" }}><p className="text-sm text-red-600">{t.error.message}</p></Page>;
  if (!d) return <Page icon={FileText} title="Resume" back={{ to: "/resumes", label: "My resumes" }}><div className="h-96 animate-pulse rounded-xl bg-slate-50" /></Page>;

  const freeUntil = new Date(d.free_rebuild_until);
  const free = freeUntil > new Date();
  const busy = d.status === "building" || rebuild.isPending;

  return (
    <Page icon={FileText}
      back={d.job_id ? { to: `/jobs/${d.job_id}`, label: d.job_title || "Job" } : { to: "/resumes", label: "My resumes" }}
      title={d.job_id ? `Resume for ${d.company || d.job_title || "this job"}` : "General ATS-friendly resume"}
      subtitle={`${d.source === "upload" ? `From ${d.source_name || "your upload"}` : "From your profile"} · made ${new Date(d.created_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}`}>
      <div className="grid gap-6 md:grid-cols-[1fr_18rem]">
        <section className="order-2 md:order-1">
          {d.status === "building" && (
            <div className="flex h-96 flex-col items-center justify-center rounded-xl border border-slate-200 text-sm text-slate-500">
              <Loader2 size={22} className="mb-3 animate-spin text-violet-500" />
              <span className="font-medium text-slate-800">Tailoring your resume…</span>
              <span className="mt-1 text-xs">Ranking your bullets for this job and fitting it to {d.pages_requested} page{d.pages_requested > 1 ? "s" : ""}.</span>
            </div>
          )}
          {d.status === "failed" && (
            <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              {d.error || "Something went wrong."} This one didn't count towards your free resumes.
            </div>
          )}
          {d.status === "ready" && (
            preview.data
              ? <iframe title="Resume preview" src={preview.data.url} className="h-[80vh] w-full rounded-xl border border-slate-200" />
              : preview.isError
                ? <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">{preview.error.message}</div>
                : <div className="flex h-96 items-center justify-center rounded-xl border border-slate-200 text-sm text-slate-400">Preparing your PDF...</div>
          )}
        </section>

        <aside className="order-1 space-y-4 md:order-2">
          {d.status === "ready" && (
            <div className="rounded-xl border border-slate-200 bg-surface p-4">
              <button onClick={() => download("pdf")}
                className="w-full rounded-lg bg-ink px-4 py-2 text-sm font-medium text-on-ink transition hover:bg-ink/90">
                Download PDF
              </button>
              <button onClick={() => download("tex")}
                className="mt-2 w-full rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
                Download LaTeX (.tex)
              </button>
              <p className="mt-2 text-xs text-slate-400">Open the .tex file in Overleaf to edit it yourself.</p>
              {d.job_id && (appliedWith.isSuccess ? (
                <p className="mt-3 rounded-md bg-emerald-50 p-2 text-xs text-emerald-800">
                  Added to your board as applied. We'll remind you to follow up in 7 days.{" "}
                  <Link to="/" className="font-medium underline">Open board</Link>
                </p>
              ) : (
                <button type="button" onClick={() => appliedWith.mutate()} disabled={appliedWith.isPending}
                  className="mt-3 w-full rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50">
                  {appliedWith.isPending ? "Saving..." : "I applied with this resume"}
                </button>
              ))}
              {appliedWith.isError && <p className="mt-1 text-xs text-red-600">{appliedWith.error.message}</p>}
              <button type="button" disabled={remove.isPending}
                onClick={() => { if (sureDelete) remove.mutate(); else { setSureDelete(true); setTimeout(() => setSureDelete(false), 4000); } }}
                className={`mt-3 w-full rounded-md px-4 py-1.5 text-xs font-medium ${sureDelete ? "bg-red-600 text-white hover:bg-red-700" : "text-slate-400 hover:bg-red-50 hover:text-red-600"}`}>
                {sureDelete ? "Sure? Delete this resume" : "Delete this resume"}
              </button>
              {remove.isError && <p className="mt-1 text-xs text-red-600">{remove.error.message}</p>}
            </div>
          )}

          {d.status === "ready" && d.ats_after && (
            <div className="rounded-xl border border-slate-200 bg-surface p-4">
              <h2 className="text-sm font-semibold text-slate-900">How you stand now</h2>
              <div className="mt-3 flex items-center justify-around">
                {d.ats_before && <AtsRing score={d.ats_before.score} size={56} label="before" />}
                <span className="text-slate-300">→</span>
                <AtsRing score={d.ats_after.score} size={72} label="ATS now" />
              </div>
              <p className="mt-2 text-center text-sm text-slate-600">
                {d.ats_before && d.ats_after.score > d.ats_before.score
                  ? `Up ${d.ats_after.score - d.ats_before.score} points for this job.`
                  : "Same score: your resume already used the job's words."}
              </p>
              <p className="mt-1 text-center text-xs text-slate-500">
                {d.job_id ? `${d.ats_after.matched.length} of ${d.ats_after.matched.length + d.ats_after.missing.length} job skills on your resume` : "General check: no job to compare with"}
                {d.match_score != null && <> · skill match <span className="font-medium text-slate-700">{d.match_score}%</span></>}
              </p>
              {d.ats_after.missing?.length > 0 && (
                <div className="mt-3 rounded-md bg-slate-50 p-2.5 text-xs text-slate-600">
                  <p>
                    <span className="font-medium text-slate-800">What's holding it back:</span> the job asks for{" "}
                    {d.ats_after.missing.slice(0, 6).join(", ")}
                    {d.ats_after.missing.length > 6 && ` and ${d.ats_after.missing.length - 6} more`}, which aren't in your profile.
                    We never add skills you haven't confirmed.
                  </p>
                  <Link to={`/jobs/${d.job_id}`} className="mt-1 inline-block font-medium text-indigo-600 hover:underline">
                    Used one of these? Confirm it on the job page, then rebuild →
                  </Link>
                </div>
              )}
              <div className="mt-2"><AtsChecks ats={d.ats_after} /></div>
            </div>
          )}

          {d.status === "ready" && (
            <div className="rounded-xl border border-slate-200 bg-surface p-4 text-sm">
              <h2 className="text-sm font-semibold text-slate-900">{d.job_id ? "What we changed for this job" : "What we changed"}</h2>
              {!d.tailored && (
                <p className="mt-2 text-amber-700">The AI was busy, so this was built from your profile as it is. Rebuild to try again.</p>
              )}
              <Changes changes={d.changes} />
              <ul className="mt-3 space-y-1 border-t border-slate-100 pt-2 text-xs text-slate-500">
                <li>{d.job_id ? "Bullets ordered by how much they matter for this job" : "Strongest bullets first"}</li>
                <li>{d.pages} page{d.pages > 1 ? "s" : ""}{d.fits === false ? " (still too long: add fewer bullets per entry)" : ""} · {d.cut.length ? `${d.cut.length} bullet${d.cut.length > 1 ? "s" : ""} cut to fit` : "nothing cut"}</li>
              </ul>
              {d.warning && <p className="mt-2 text-amber-700">{d.warning}</p>}
            </div>
          )}

          {d.status !== "building" && (
            <div className="rounded-xl border border-slate-200 bg-surface p-4 text-sm">
              <h2 className="text-sm font-semibold text-slate-900">Change it</h2>
              <div className="mt-2 inline-flex rounded-lg border border-slate-300 p-0.5" role="group" aria-label="Pages">
                {[1, 2].map((n) => (
                  <button key={n} type="button" disabled={busy}
                    onClick={() => n !== d.pages_requested && rebuild.mutate({ pages: n })}
                    className={`rounded px-3 py-1 ${d.pages_requested === n ? "bg-ink text-on-ink" : "text-slate-600 hover:text-slate-900"}`}>
                    {n} page{n > 1 ? "s" : ""}
                  </button>
                ))}
              </div>
              {d.status === "failed" && (
                <button disabled={busy} onClick={() => rebuild.mutate({})}
                  className="ml-3 text-sm font-medium text-indigo-600 hover:underline disabled:opacity-50">Try again</button>
              )}
              <p className="mt-2 text-xs text-slate-400">
                {free
                  ? `Changes are free until ${freeUntil.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}.`
                  : "Changes now start a new resume (uses one free resume)."}
              </p>
              {rebuild.isError && <p className="mt-2 text-red-600">{rebuild.error.message}</p>}
            </div>
          )}

          {d.status === "ready" && d.cut.length > 0 && (
            <div className="rounded-xl border border-slate-200 bg-surface p-4 text-sm">
              <h2 className="text-sm font-semibold text-slate-900">Cut to fit</h2>
              <p className="mt-1 text-xs text-slate-500">The least relevant bullets for this job. Tick any you want back.</p>
              <ul className="mt-2 space-y-2">
                {d.cut.map((c) => (
                  <li key={c.original}>
                    <label className="flex cursor-pointer gap-2">
                      <input type="checkbox" className="mt-0.5 accent-indigo-600" checked={restore.includes(c.original)}
                        onChange={(e) => setRestore(e.target.checked ? [...restore, c.original] : restore.filter((x) => x !== c.original))} />
                      <span>
                        <span className="block text-xs text-slate-400">{c.entry}</span>
                        <span className="text-slate-700">{c.original}</span>
                      </span>
                    </label>
                  </li>
                ))}
              </ul>
              <button disabled={!restore.length || busy} onClick={() => rebuild.mutate({ restore })}
                className="mt-3 w-full rounded-md border border-indigo-300 px-3 py-1.5 text-sm font-medium text-indigo-700 hover:bg-indigo-50 disabled:opacity-50">
                Put back {restore.length || ""} and rebuild
              </button>
              <p className="mt-1 text-xs text-slate-400">Something else may be cut to keep the page count.</p>
            </div>
          )}
        </aside>
      </div>
    </Page>
  );
}

// What tailoring changed: skills in the job's words, skills you have through another one, reworded bullets.
function Changes({ changes }) {
  const [showAll, setShowAll] = useState(false);
  if (!changes) return <p className="mt-2 text-slate-500">Rebuild to see the full list of changes.</p>;
  const { renamed = [], added = [], rewrites = [], summary } = changes;
  if (!renamed.length && !added.length && !rewrites.length && !summary) {
    return <p className="mt-2 text-slate-600">Your profile already matched this job's wording, so only the order changed.</p>;
  }
  const shown = showAll ? rewrites : rewrites.slice(0, 2);
  return (
    <div className="mt-2 space-y-3">
      {renamed.length > 0 && (
        <div>
          <p className="text-xs font-medium text-slate-700">Skills written the way the job writes them</p>
          <ul className="mt-1 space-y-0.5 text-xs text-slate-600">
            {renamed.map((r) => (
              <li key={r.from}><span className="text-slate-400 line-through">{r.from}</span> → <span className="font-medium text-slate-800">{r.to}</span></li>
            ))}
          </ul>
        </div>
      )}
      {added.length > 0 && (
        <div>
          <p className="text-xs font-medium text-slate-700">Added: skills the job names that you already have</p>
          <ul className="mt-1 space-y-0.5 text-xs text-slate-600">
            {added.map((a) => (
              <li key={a.skill}><span className="font-medium text-emerald-700">+ {a.skill}</span> <span className="text-slate-400">(you know {a.because})</span></li>
            ))}
          </ul>
        </div>
      )}
      {summary && <p className="text-xs text-slate-600"><span className="font-medium text-slate-700">Summary</span> reworded for this role.</p>}
      {rewrites.length > 0 && (
        <div>
          <p className="text-xs font-medium text-slate-700">{rewrites.length} bullet{rewrites.length > 1 ? "s" : ""} reworded (same facts)</p>
          <p className="text-[11px] text-slate-400"><span className="rounded bg-emerald-100 px-0.5 text-emerald-900">added</span> <span className="text-red-400 line-through">removed</span></p>
          <ul className="mt-1 space-y-2">
            {shown.map((r) => (
              <li key={r.before} className="text-xs leading-relaxed text-slate-700">
                {r.diff ? (
                  r.diff.map(([op, text], i) => (
                    <span key={i}>
                      {i > 0 && " "}
                      {op === "=" ? text
                        : op === "+" ? <span className="rounded bg-emerald-100 px-0.5 text-emerald-900">{text}</span>
                        : <span className="text-red-400 line-through">{text}</span>}
                    </span>
                  ))
                ) : (
                  <>
                    <p className="text-slate-400 line-through">{r.before}</p>
                    <p className="text-slate-800">{r.after}</p>
                  </>
                )}
              </li>
            ))}
          </ul>
          {rewrites.length > 2 && (
            <button type="button" onClick={() => setShowAll(!showAll)} className="mt-1 text-xs font-medium text-indigo-600 hover:underline">
              {showAll ? "Show less" : `Show all ${rewrites.length}`}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
