import { useEffect, useRef, useState } from "react";
import { useProfile, useSaveProfile } from "../hooks/useProfile.js";
import LinkCheck from "../components/LinkCheck.jsx";
import SkillAnswers from "../components/SkillAnswers.jsx";
import {
  AchievementsSection, CertificationsSection, CourseworkSection, PositionsSection, SkillsSection,
  extrasToForm, extrasToPayload,
} from "../components/ProfileExtras.jsx";

const inputCls =
  "w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none disabled:bg-slate-100 disabled:text-slate-400";
const addBtn = "text-sm font-medium text-indigo-600 hover:text-indigo-700";
const removeBtn = "text-sm text-red-600 hover:text-red-700";

const emptyLink = () => ({ label: "", url: "" });
const emptyBullet = () => ({ text: "", priority: 50 });
const emptyEducation = () => ({ degree: "", institution: "", score: "", start_date: "", end_date: "" });
const emptyExperience = () => ({
  role: "", company: "", location: "", start_date: "", end_date: "", current: false, bullets: [],
});
const emptyProject = () => ({ name: "", description: "", bullets: [], links: [] });

// Backend uses "YYYY-MM-DD" (or null); <input type="month"> uses "YYYY-MM".
const toMonth = (d) => (d ? d.slice(0, 7) : "");
const fromMonth = (m) => (m ? `${m}-01` : null);
const orNull = (s) => (s && s.trim() ? s.trim() : null);
const patchAt = (list, i, patch) => list.map((item, j) => (j === i ? { ...item, ...patch } : item));
const dropAt = (list, i) => list.filter((_, j) => j !== i);

function toForm(p) {
  return {
    full_name: p.full_name ?? "",
    headline: p.headline ?? "",
    phone: p.phone ?? "",
    location: p.location ?? "",
    summary: p.summary ?? "",
    years_experience: p.years_experience ?? "",
    links: p.links.map((l) => ({ label: l.label ?? "", url: l.url ?? "" })),
    education: p.education.map((e) => ({
      degree: e.degree ?? "",
      institution: e.institution ?? "",
      score: e.score ?? "",
      start_date: toMonth(e.start_date),
      end_date: toMonth(e.end_date),
    })),
    experiences: p.experiences.map((x) => ({
      role: x.role ?? "",
      company: x.company ?? "",
      location: x.location ?? "",
      start_date: toMonth(x.start_date),
      end_date: toMonth(x.end_date),
      current: !x.end_date,
      bullets: x.bullets.map((b) => ({ text: b.text ?? "", priority: b.priority ?? 50 })),
    })),
    projects: p.projects.map((pr) => ({
      name: pr.name ?? "",
      description: pr.description ?? "",
      bullets: pr.bullets.map((b) => ({ text: b.text ?? "", priority: b.priority ?? 50 })),
      links: pr.links.map((l) => ({ label: l.label ?? "", url: l.url ?? "" })),
    })),
    ...extrasToForm(p),
  };
}

const bulletsPayload = (bullets) =>
  bullets.filter((b) => b.text.trim()).map((b) => ({ text: b.text.trim(), priority: b.priority ?? 50 }));
const KNOWN_SITES = { "linkedin.com": "LinkedIn", "github.com": "GitHub", "leetcode.com": "LeetCode" };
const guessLabel = (url) => {
  try {
    const host = new URL(url).hostname.replace(/^www\./, "");
    return KNOWN_SITES[host] || "Portfolio";
  } catch {
    return "Link";
  }
};
const linksPayload = (links) =>
  links
    .map((l) => {
      let label = l.label.trim();
      let url = l.url.trim();
      if (!url && /^(https?:\/\/|mailto:)/i.test(label)) [url, label] = [label, ""];
      if (url && !/^(https?:\/\/|mailto:)/i.test(url)) url = `https://${url}`;
      return { label: label || guessLabel(url), url };
    })
    .filter((l) => l.url);

function toPayload(f) {
  return {
    full_name: orNull(f.full_name),
    headline: orNull(f.headline),
    phone: orNull(f.phone),
    location: orNull(f.location),
    summary: orNull(f.summary),
    years_experience: f.years_experience === "" ? null : Number(f.years_experience),
    country: "IN",
    links: linksPayload(f.links),
    education: f.education.map((e) => ({
      degree: e.degree.trim(),
      institution: e.institution.trim(),
      score: orNull(e.score),
      start_date: fromMonth(e.start_date),
      end_date: fromMonth(e.end_date),
    })),
    experiences: f.experiences.map((x) => ({
      role: x.role.trim(),
      company: x.company.trim(),
      location: orNull(x.location),
      start_date: fromMonth(x.start_date),
      end_date: x.current ? null : fromMonth(x.end_date),
      bullets: bulletsPayload(x.bullets),
    })),
    projects: f.projects.map((p) => ({
      name: p.name.trim(),
      description: orNull(p.description),
      bullets: bulletsPayload(p.bullets),
      links: linksPayload(p.links),
    })),
    ...extrasToPayload(f),
  };
}

function Field({ label, children }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block text-slate-600">{label}</span>
      {children}
    </label>
  );
}

function Section({ title, children }) {
  return (
    <section className="mt-8">
      <h2 className="mb-3 border-b border-slate-200 pb-2 text-lg font-medium text-slate-900">{title}</h2>
      {children}
    </section>
  );
}

function BasicsSection({ form, profile, field }) {
  return (
    <Section title="Basics">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Full name"><input className={inputCls} value={form.full_name} onChange={field("full_name")} /></Field>
        <Field label="Headline"><input className={inputCls} value={form.headline} onChange={field("headline")} /></Field>
        <Field label="Phone"><input className={inputCls} value={form.phone} onChange={field("phone")} /></Field>
        <Field label="Location"><input className={inputCls} value={form.location} onChange={field("location")} /></Field>
        <Field label="Years of experience">
          <input type="number" min="0" step="0.5" className={inputCls} value={form.years_experience}
            onChange={field("years_experience")} />
        </Field>
        <Field label="Email">
          <input className={inputCls} value={profile.email ?? ""} disabled readOnly />
        </Field>
        <Field label="Experience level">
          <input className={inputCls} value={profile.experience_level ?? "Not set"} disabled readOnly />
        </Field>
      </div>
      <div className="mt-4">
        <Field label="Summary">
          <textarea rows={4} className={inputCls} value={form.summary} onChange={field("summary")} />
        </Field>
      </div>
    </Section>
  );
}

function LinksEditor({ links, onChange }) {
  const patch = (i, p) => onChange(patchAt(links, i, p));
  return (
    <div className="space-y-2">
      {links.map((link, i) => (
        <div key={i} className="flex gap-2">
          <input list="link-labels" placeholder="Name (GitHub)" value={link.label} className={`${inputCls} !w-36 shrink-0`}
            onChange={(e) => patch(i, { label: e.target.value })} />
          <input type="url" placeholder="https://github.com/you" value={link.url} className={`${inputCls} min-w-0 flex-1`}
            onChange={(e) => patch(i, { url: e.target.value })} />
          <button type="button" onClick={() => onChange(dropAt(links, i))} className={removeBtn}>Remove</button>
        </div>
      ))}
      <button type="button" onClick={() => onChange([...links, emptyLink()])} className={addBtn}>+ Add link</button>
    </div>
  );
}

function BulletsEditor({ bullets, onChange }) {
  return (
    <div className="space-y-2">
      {bullets.map((b, i) => (
        <div key={i} className="flex gap-2">
          <input value={b.text} placeholder="Bullet point" className={`${inputCls} flex-1`}
            onChange={(e) => onChange(patchAt(bullets, i, { text: e.target.value }))} />
          <button type="button" onClick={() => onChange(dropAt(bullets, i))} className={removeBtn}>Remove</button>
        </div>
      ))}
      <button type="button" onClick={() => onChange([...bullets, emptyBullet()])} className={addBtn}>
        + Add bullet
      </button>
    </div>
  );
}

function LinksSection({ links, onChange }) {
  return (
    <Section title="Links">
      <LinksEditor links={links} onChange={onChange} />
    </Section>
  );
}

function EducationSection({ items, onChange }) {
  const patch = (i, p) => onChange(patchAt(items, i, p));
  return (
    <Section title="Education">
      {items.map((e, i) => (
        <div key={i} className="mb-4 rounded-lg border border-slate-200 p-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Degree"><input className={inputCls} value={e.degree} onChange={(ev) => patch(i, { degree: ev.target.value })} /></Field>
            <Field label="Institution"><input className={inputCls} value={e.institution} onChange={(ev) => patch(i, { institution: ev.target.value })} /></Field>
            <Field label="Score"><input className={inputCls} value={e.score} onChange={(ev) => patch(i, { score: ev.target.value })} /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Start"><input type="month" className={inputCls} value={e.start_date} onChange={(ev) => patch(i, { start_date: ev.target.value })} /></Field>
              <Field label="End"><input type="month" className={inputCls} value={e.end_date} onChange={(ev) => patch(i, { end_date: ev.target.value })} /></Field>
            </div>
          </div>
          <button type="button" onClick={() => onChange(dropAt(items, i))} className={`${removeBtn} mt-3`}>
            Remove education
          </button>
        </div>
      ))}
      <button type="button" onClick={() => onChange([...items, emptyEducation()])} className={addBtn}>
        + Add education
      </button>
    </Section>
  );
}

function ExperienceSection({ items, onChange }) {
  const patch = (i, p) => onChange(patchAt(items, i, p));
  return (
    <Section title="Experience">
      {items.map((x, i) => (
        <div key={i} className="mb-4 rounded-lg border border-slate-200 p-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Role"><input className={inputCls} value={x.role} onChange={(e) => patch(i, { role: e.target.value })} /></Field>
            <Field label="Company"><input className={inputCls} value={x.company} onChange={(e) => patch(i, { company: e.target.value })} /></Field>
            <Field label="Location"><input className={inputCls} value={x.location} onChange={(e) => patch(i, { location: e.target.value })} /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Start"><input type="month" className={inputCls} value={x.start_date} onChange={(e) => patch(i, { start_date: e.target.value })} /></Field>
              <Field label="End"><input type="month" disabled={x.current} className={inputCls} value={x.end_date} onChange={(e) => patch(i, { end_date: e.target.value })} /></Field>
            </div>
          </div>
          <label className="mt-3 flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={x.current}
              onChange={(e) => patch(i, { current: e.target.checked, end_date: e.target.checked ? "" : x.end_date })} />
            Current job
          </label>
          <div className="mt-4">
            <p className="mb-2 text-sm text-slate-600">Bullets</p>
            <BulletsEditor bullets={x.bullets} onChange={(bullets) => patch(i, { bullets })} />
          </div>
          <button type="button" onClick={() => onChange(dropAt(items, i))} className={`${removeBtn} mt-4`}>
            Remove experience
          </button>
        </div>
      ))}
      <button type="button" onClick={() => onChange([...items, emptyExperience()])} className={addBtn}>
        + Add experience
      </button>
    </Section>
  );
}

function ProjectsSection({ items, onChange }) {
  const patch = (i, p) => onChange(patchAt(items, i, p));
  return (
    <Section title="Projects">
      {items.map((pr, i) => (
        <div key={i} className="mb-4 rounded-lg border border-slate-200 p-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Name"><input className={inputCls} value={pr.name} onChange={(e) => patch(i, { name: e.target.value })} /></Field>
            <Field label="Description"><input className={inputCls} value={pr.description} onChange={(e) => patch(i, { description: e.target.value })} /></Field>
          </div>
          <div className="mt-4">
            <p className="mb-2 text-sm text-slate-600">Bullets</p>
            <BulletsEditor bullets={pr.bullets} onChange={(bullets) => patch(i, { bullets })} />
          </div>
          <div className="mt-4">
            <p className="mb-2 text-sm text-slate-600">Links</p>
            <LinksEditor links={pr.links} onChange={(links) => patch(i, { links })} />
          </div>
          <button type="button" onClick={() => onChange(dropAt(items, i))} className={`${removeBtn} mt-4`}>
            Remove project
          </button>
        </div>
      ))}
      <button type="button" onClick={() => onChange([...items, emptyProject()])} className={addBtn}>
        + Add project
      </button>
    </Section>
  );
}

function ProfileForm({ profile }) {
  const [form, setForm] = useState(() => toForm(profile));
  const [saved, setSaved] = useState(false);
  const save = useSaveProfile();
  const timer = useRef(null);

  useEffect(() => () => clearTimeout(timer.current), []);

  const field = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));
  const setList = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));

  const onSubmit = (e) => {
    e.preventDefault();
    setSaved(false);
    save.mutate(toPayload(form), {
      onSuccess: () => {
        setSaved(true);
        clearTimeout(timer.current);
        timer.current = setTimeout(() => setSaved(false), 2000);
      },
    });
  };

  const err = save.error;
  const validationErrors = err?.status === 422 ? err.details?.errors ?? [] : [];

  return (
    <main className="mx-auto max-w-3xl px-4 py-8 pb-24">
      <div className="flex items-center justify-between gap-4">
        <h1 className="text-2xl font-medium text-slate-900">Your profile</h1>
        <div className="flex items-center gap-3">
          {saved && <span className="text-sm font-medium text-emerald-600">Saved</span>}
          <button type="submit" form="profile-form" disabled={save.isPending}
            className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50">
            {save.isPending ? "Saving..." : "Save profile"}
          </button>
        </div>
      </div>
      <p className="mt-1 text-sm text-slate-500">This is used to tailor resumes. Fill in as much as you can.</p>

      <form id="profile-form" onSubmit={onSubmit}>
        <BasicsSection form={form} profile={profile} field={field} />
        <LinksSection links={form.links} onChange={setList("links")} />
        <LinkCheck />
        <EducationSection items={form.education} onChange={setList("education")} />
        <ExperienceSection items={form.experiences} onChange={setList("experiences")} />
        <SkillsSection skills={form.skills} onChange={setList("skills")} />
        <SkillAnswers skills={form.skills} onSkillsChange={setList("skills")} />
        <ProjectsSection items={form.projects} onChange={setList("projects")} />
        <CertificationsSection items={form.certifications} onChange={setList("certifications")} />
        <AchievementsSection items={form.achievements} onChange={setList("achievements")} />
        <PositionsSection items={form.positions} onChange={setList("positions")} />
        <CourseworkSection courses={form.coursework} onChange={setList("coursework")} />

        <datalist id="link-labels">
          <option value="LinkedIn" />
          <option value="GitHub" />
          <option value="LeetCode" />
          <option value="Portfolio" />
          <option value="Live demo" />
        </datalist>

        {err && (
          <div className="mt-6 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {validationErrors.length > 0 ? (
              <ul className="list-disc space-y-1 pl-5">
                {validationErrors.map((ve, i) => (
                  <li key={i}>
                    {(ve.loc || []).filter((p) => p !== "body").join(" → ")}
                    {ve.loc?.length ? ": " : ""}
                    {ve.msg}
                  </li>
                ))}
              </ul>
            ) : (
              <p>{err.message}</p>
            )}
          </div>
        )}

        <div className="sticky bottom-0 mt-8 flex items-center gap-4 border-t border-slate-200 bg-surface py-4">
          <button
            type="submit"
            disabled={save.isPending}
            className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {save.isPending ? "Saving..." : "Save profile"}
          </button>
          {saved && <span className="text-sm font-medium text-emerald-600">Saved</span>}
        </div>
      </form>
    </main>
  );
}

export default function Profile() {
  const profile = useProfile();

  if (!profile.data) {
    if (profile.isError) return <p className="mx-auto max-w-3xl px-4 py-8 text-red-600">{profile.error.message}</p>;
    return <p className="mx-auto max-w-3xl px-4 py-8 text-slate-500">Loading profile...</p>;
  }
  return <ProfileForm profile={profile.data} />;
}
