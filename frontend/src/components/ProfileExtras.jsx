// Skills, certifications, achievements, positions of responsibility and coursework for the profile form.
import TagInput from "./TagInput.jsx";

const inputCls =
  "w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none";
const addBtn = "text-sm font-medium text-indigo-600 hover:text-indigo-700";
const removeBtn = "text-sm text-red-600 hover:text-red-700";

const toMonth = (d) => (d ? d.slice(0, 7) : "");
const fromMonth = (m) => (m ? `${m}-01` : null);
const orNull = (s) => (s && s.trim() ? s.trim() : null);
const patchAt = (list, i, patch) => list.map((item, j) => (j === i ? { ...item, ...patch } : item));
const dropAt = (list, i) => list.filter((_, j) => j !== i);

export function extrasToForm(p) {
  return {
    skills: p.skills ?? [],
    coursework: p.coursework ?? [],
    certifications: (p.certifications ?? []).map((c) => ({
      name: c.name ?? "", issuer: c.issuer ?? "", issued_on: toMonth(c.issued_on), url: c.url ?? "",
    })),
    achievements: (p.achievements ?? []).map((a) => ({
      title: a.title ?? "", description: a.description ?? "", achieved_on: toMonth(a.achieved_on),
    })),
    positions: (p.positions ?? []).map((x) => ({
      role: x.role ?? "", organization: x.organization ?? "", start_date: toMonth(x.start_date),
      end_date: toMonth(x.end_date), current: !x.end_date && !!x.start_date, description: x.description ?? "",
    })),
  };
}

const withScheme = (u) => (u && !/^https?:\/\//i.test(u) ? `https://${u}` : u);

export function extrasToPayload(f) {
  return {
    skills: f.skills,
    coursework: f.coursework,
    certifications: f.certifications.filter((c) => c.name.trim()).map((c) => ({
      name: c.name.trim(), issuer: orNull(c.issuer), issued_on: fromMonth(c.issued_on), url: orNull(withScheme(c.url.trim())),
    })),
    achievements: f.achievements.filter((a) => a.title.trim()).map((a) => ({
      title: a.title.trim(), description: orNull(a.description), achieved_on: fromMonth(a.achieved_on),
    })),
    positions: f.positions.filter((x) => x.role.trim() || x.organization.trim()).map((x) => ({
      role: x.role.trim(), organization: x.organization.trim(), start_date: fromMonth(x.start_date),
      end_date: x.current ? null : fromMonth(x.end_date), description: orNull(x.description),
    })),
  };
}

function Section({ title, hint, children }) {
  return (
    <section className="mt-8">
      <div className="mb-3 border-b border-slate-200 pb-2">
        <h2 className="text-lg font-medium text-slate-900">{title}</h2>
        {hint && <p className="text-sm text-slate-500">{hint}</p>}
      </div>
      {children}
    </section>
  );
}

function Field({ label, children, className = "" }) {
  return (
    <label className={`block text-sm ${className}`}>
      <span className="mb-1 block text-slate-600">{label}</span>
      {children}
    </label>
  );
}

function Repeater({ items, onChange, empty, addLabel, removeLabel, children }) {
  return (
    <>
      {items.map((item, i) => (
        <div key={i} className="mb-4 rounded-lg border border-slate-200 p-4">
          {children(item, (p) => onChange(patchAt(items, i, p)))}
          <button type="button" onClick={() => onChange(dropAt(items, i))} className={`${removeBtn} mt-3`}>
            {removeLabel}
          </button>
        </div>
      ))}
      <button type="button" onClick={() => onChange([...items, empty()])} className={addBtn}>{addLabel}</button>
    </>
  );
}

export function SkillsSection({ skills, onChange }) {
  return (
    <Section title="Skills" hint="Languages, frameworks and tools. Press Enter or comma to add.">
      <TagInput values={skills} onChange={onChange} placeholder="e.g. Python, React, SQL" />
    </Section>
  );
}

export function CertificationsSection({ items, onChange }) {
  return (
    <Section title="Certifications">
      <Repeater items={items} onChange={onChange} addLabel="+ Add certification" removeLabel="Remove certification"
        empty={() => ({ name: "", issuer: "", issued_on: "", url: "" })}>
        {(c, patch) => (
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Name"><input className={inputCls} value={c.name} onChange={(e) => patch({ name: e.target.value })} /></Field>
            <Field label="Issued by"><input className={inputCls} value={c.issuer} onChange={(e) => patch({ issuer: e.target.value })} /></Field>
            <Field label="Date"><input type="month" className={inputCls} value={c.issued_on} onChange={(e) => patch({ issued_on: e.target.value })} /></Field>
            <Field label="Certificate link (optional)"><input className={inputCls} placeholder="https://" value={c.url} onChange={(e) => patch({ url: e.target.value })} /></Field>
          </div>
        )}
      </Repeater>
    </Section>
  );
}

export function AchievementsSection({ items, onChange }) {
  return (
    <Section title="Achievements" hint="Hackathons, ranks, awards, scholarships.">
      <Repeater items={items} onChange={onChange} addLabel="+ Add achievement" removeLabel="Remove achievement"
        empty={() => ({ title: "", description: "", achieved_on: "" })}>
        {(a, patch) => (
          <div className="grid gap-3 sm:grid-cols-[1fr_10rem]">
            <Field label="Achievement"><input className={inputCls} placeholder="Winner, Smart India Hackathon 2025" value={a.title} onChange={(e) => patch({ title: e.target.value })} /></Field>
            <Field label="Date"><input type="month" className={inputCls} value={a.achieved_on} onChange={(e) => patch({ achieved_on: e.target.value })} /></Field>
            <Field label="Details (optional)" className="sm:col-span-2"><input className={inputCls} value={a.description} onChange={(e) => patch({ description: e.target.value })} /></Field>
          </div>
        )}
      </Repeater>
    </Section>
  );
}

export function PositionsSection({ items, onChange }) {
  return (
    <Section title="Positions of responsibility" hint="Clubs, college fests, student bodies, volunteering.">
      <Repeater items={items} onChange={onChange} addLabel="+ Add position" removeLabel="Remove position"
        empty={() => ({ role: "", organization: "", start_date: "", end_date: "", current: false, description: "" })}>
        {(x, patch) => (
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Role"><input className={inputCls} placeholder="Tech Lead" value={x.role} onChange={(e) => patch({ role: e.target.value })} /></Field>
            <Field label="Organization"><input className={inputCls} placeholder="Coding Club, COEP" value={x.organization} onChange={(e) => patch({ organization: e.target.value })} /></Field>
            <Field label="Start"><input type="month" className={inputCls} value={x.start_date} onChange={(e) => patch({ start_date: e.target.value })} /></Field>
            <Field label="End">
              <input type="month" className={inputCls} value={x.current ? "" : x.end_date} disabled={x.current}
                onChange={(e) => patch({ end_date: e.target.value })} />
              <span className="mt-1 flex items-center gap-2 text-slate-600">
                <input type="checkbox" checked={x.current} onChange={(e) => patch({ current: e.target.checked })} /> Current
              </span>
            </Field>
            <Field label="What you did (optional)" className="sm:col-span-2"><input className={inputCls} value={x.description} onChange={(e) => patch({ description: e.target.value })} /></Field>
          </div>
        )}
      </Repeater>
    </Section>
  );
}

export function CourseworkSection({ courses, onChange }) {
  return (
    <Section title="Relevant coursework" hint="Optional. Useful for freshers, e.g. DBMS, Operating Systems.">
      <TagInput values={courses} onChange={onChange} placeholder="e.g. DBMS, Computer Networks" max={30} />
    </Section>
  );
}
