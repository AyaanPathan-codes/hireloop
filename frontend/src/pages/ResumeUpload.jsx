import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { applyResume, getResume, uploadResume } from "../api/resumes.js";

const MAX_BYTES = 5 * 1024 * 1024;
const input = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none";

// Step 1: pick a file -> Step 2: wait for parsing -> Step 3: review and apply to profile.
export default function ResumeUpload() {
  const [resumeId, setResumeId] = useState(null);
  return (
    <main className="mx-auto max-w-3xl px-4 py-8">
      <h1 className="text-2xl font-medium text-slate-900">Import your resume</h1>
      <p className="mt-1 text-sm text-slate-500">
        We read your resume and fill in your profile. You check everything before it is saved.
      </p>
      {resumeId ? <ParseStatus id={resumeId} onRestart={() => setResumeId(null)} />
                : <Picker onUploaded={setResumeId} />}
    </main>
  );
}

function Picker({ onUploaded }) {
  const fileRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [localError, setLocalError] = useState("");
  const upload = useMutation({ mutationFn: uploadResume, onSuccess: (r) => onUploaded(r.id) });

  const pick = (file) => {
    setLocalError("");
    if (!file) return;
    if (!/\.(pdf|docx)$/i.test(file.name)) return setLocalError("Upload a PDF or DOCX file.");
    if (file.size > MAX_BYTES) return setLocalError("File is larger than 5 MB.");
    upload.mutate(file);
  };

  return (
    <div
      onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => { e.preventDefault(); setDragging(false); pick(e.dataTransfer.files[0]); }}
      className={`mt-6 flex flex-col items-center rounded-xl border-2 border-dashed p-10 text-center transition ${
        dragging ? "border-indigo-500 bg-indigo-50" : "border-slate-300"}`}
    >
      <p className="font-medium text-slate-800">Drop your resume here</p>
      <p className="mt-1 text-sm text-slate-500">PDF or DOCX, up to 5 MB</p>
      <button type="button" disabled={upload.isPending} onClick={() => fileRef.current?.click()}
        className="mt-4 rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50">
        {upload.isPending ? "Uploading..." : "Choose file"}
      </button>
      <input ref={fileRef} type="file" accept=".pdf,.docx" className="hidden"
        onChange={(e) => pick(e.target.files[0])} />
      {(localError || upload.isError) && (
        <p className="mt-3 text-sm text-red-600">{localError || upload.error.message}</p>
      )}
    </div>
  );
}

function ParseStatus({ id, onRestart }) {
  const resume = useQuery({
    queryKey: ["resume", id],
    queryFn: () => getResume(id),
    refetchInterval: (q) => (q.state.data && q.state.data.status !== "parsing" ? false : 2000),
    refetchIntervalInBackground: true,
  });
  const r = resume.data;
  const [startedAt] = useState(() => Date.now());
  const slow = Date.now() - startedAt > 90_000;

  if (!r || r.status === "parsing") {
    return (
      <div className="mt-6 rounded-xl border border-slate-200 p-8 text-center">
        <div className="mx-auto h-8 w-8 animate-spin rounded-full border-4 border-slate-200 border-t-indigo-600" />
        <p className="mt-4 font-medium text-slate-800">Reading your resume...</p>
        <p className="mt-1 text-sm text-slate-500">This usually takes a few seconds.</p>
        {slow && (
          <p className="mt-3 text-sm text-amber-700">
            This is taking longer than usual. Check that the backend is running; you can also leave this page and
            come back later.
          </p>
        )}
      </div>
    );
  }
  if (r.status === "failed") {
    return (
      <div className="mt-6 rounded-xl border border-red-200 bg-red-50 p-6">
        <p className="font-medium text-red-800">We couldn't read this resume</p>
        <p className="mt-1 text-sm text-red-700">{r.error}</p>
        <button onClick={onRestart} className="mt-4 text-sm font-medium text-indigo-600">Try another file</button>
      </div>
    );
  }
  return <Review id={id} initial={r.parsed} onRestart={onRestart} />;
}

function Review({ id, initial, onRestart }) {
  const [data, setData] = useState(initial);
  const navigate = useNavigate();
  const qc = useQueryClient();
  const apply = useMutation({
    mutationFn: () => applyResume(id, data),
    onSuccess: (profile) => {
      qc.setQueryData(["profile"], profile);
      qc.invalidateQueries({ queryKey: ["missing-info"] });
      navigate("/profile");
    },
  });
  const set = (k) => (e) => setData({ ...data, [k]: e.target.value || null });
  const drop = (k, i) => setData({ ...data, [k]: data[k].filter((_, j) => j !== i) });

  return (
    <div className="mt-6 space-y-6">
      <div className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">
        Check the details below. Remove anything that is wrong; you can edit the rest on your profile after.
      </div>

      <Card title="Basics">
        <div className="grid gap-3 sm:grid-cols-2">
          {[["full_name", "Full name"], ["phone", "Phone"], ["location", "City"], ["headline", "Headline"]].map(([k, label]) => (
            <label key={k} className="text-sm text-slate-600">{label}
              <input className={`${input} mt-1`} value={data[k] ?? ""} onChange={set(k)} />
            </label>
          ))}
        </div>
        <List items={data.links} onRemove={(i) => drop("links", i)}
          render={(l) => <><span className="font-medium">{l.label}</span> <span className="text-slate-500">{l.url}</span></>} />
      </Card>

      <Card title="Education" empty={!data.education.length}>
        <List items={data.education} onRemove={(i) => drop("education", i)} render={(e) => (
          <><p className="font-medium">{e.degree}</p>
            <p className="text-slate-500">{e.institution}{e.score && ` · ${e.score}`} · <Dates s={e.start_date} e={e.end_date} /></p></>
        )} />
      </Card>

      <Card title="Experience" empty={!data.experiences.length}>
        <List items={data.experiences} onRemove={(i) => drop("experiences", i)} render={(x) => (
          <><p className="font-medium">{x.role} · {x.company}</p>
            <p className="text-slate-500"><Dates s={x.start_date} e={x.end_date} current /></p>
            <Bullets items={x.bullets} /></>
        )} />
      </Card>

      <Card title="Projects" empty={!data.projects.length}>
        <List items={data.projects} onRemove={(i) => drop("projects", i)} render={(p) => (
          <><p className="font-medium">{p.name}</p>
            {p.description && <p className="text-slate-500">{p.description}</p>}
            <Bullets items={p.bullets} /></>
        )} />
      </Card>

      {data.skills.length > 0 && (
        <Card title="Skills found">
          <div className="flex flex-wrap gap-2">
            {data.skills.map((s) => (
              <span key={s} className="rounded-full bg-slate-100 px-3 py-1 text-xs text-slate-700">{s}</span>
            ))}
          </div>
        </Card>
      )}

      {apply.isError && <p className="text-sm text-red-600">{apply.error.message}</p>}
      <div className="flex items-center gap-4 border-t border-slate-200 pt-4">
        <button onClick={() => apply.mutate()} disabled={apply.isPending}
          className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50">
          {apply.isPending ? "Saving..." : "Looks good, save to profile"}
        </button>
        <button onClick={onRestart} className="text-sm text-slate-600 hover:text-slate-900">Upload a different file</button>
      </div>
      <p className="text-xs text-slate-500">
        Saving replaces the education, experience and projects on your profile. Your years of experience are kept.
      </p>
    </div>
  );
}

function Card({ title, empty, children }) {
  return (
    <section className="rounded-xl border border-slate-200 p-5">
      <h2 className="mb-3 font-medium text-slate-900">{title}</h2>
      {empty ? <p className="text-sm text-slate-400">Nothing found.</p> : children}
    </section>
  );
}

function List({ items, render, onRemove }) {
  if (!items?.length) return null;
  return (
    <ul className="mt-3 divide-y divide-slate-100 text-sm">
      {items.map((item, i) => (
        <li key={i} className="flex items-start justify-between gap-4 py-3">
          <div className="min-w-0">{render(item)}</div>
          <button onClick={() => onRemove(i)} className="shrink-0 text-xs text-slate-400 hover:text-red-600">Remove</button>
        </li>
      ))}
    </ul>
  );
}

function Bullets({ items }) {
  if (!items?.length) return null;
  return <ul className="mt-1 list-disc space-y-0.5 pl-5 text-slate-700">{items.map((b, i) => <li key={i}>{b}</li>)}</ul>;
}

function Dates({ s, e, current }) {
  const fmt = (v) => (v ? new Date(`${v}-01`).toLocaleDateString(undefined, { month: "short", year: "numeric" }) : "?");
  return <>{fmt(s)} – {e ? fmt(e) : current ? "Present" : "?"}</>;
}
