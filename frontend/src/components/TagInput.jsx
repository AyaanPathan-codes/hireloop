import { useState } from "react";

// Chips with an input: Enter or comma adds, Backspace on empty input removes the last one.
// Duplicates are ignored case-insensitively (the server also merges "React.js" and "react").
export default function TagInput({ values, onChange, placeholder, max = 100 }) {
  const [draft, setDraft] = useState("");

  const add = (raw) => {
    const parts = raw.split(",").map((s) => s.trim()).filter(Boolean);
    if (!parts.length) return;
    const seen = new Set(values.map((v) => v.toLowerCase()));
    const next = [...values];
    for (const p of parts) {
      if (!seen.has(p.toLowerCase()) && next.length < max) {
        seen.add(p.toLowerCase());
        next.push(p.slice(0, 60));
      }
    }
    onChange(next);
    setDraft("");
  };

  return (
    <div className="flex flex-wrap items-center gap-2 rounded-md border border-slate-300 p-2 focus-within:border-indigo-500">
      {values.map((v, i) => (
        <span key={v} className="flex items-center gap-1 rounded-full bg-indigo-50 py-1 pl-3 pr-2 text-sm text-indigo-800">
          {v}
          <button type="button" aria-label={`Remove ${v}`} onClick={() => onChange(values.filter((_, j) => j !== i))}
            className="rounded-full px-1 text-indigo-400 hover:bg-indigo-100 hover:text-indigo-700">×</button>
        </span>
      ))}
      <input
        value={draft}
        placeholder={values.length ? "" : placeholder}
        onChange={(e) => (e.target.value.includes(",") ? add(e.target.value) : setDraft(e.target.value))}
        onKeyDown={(e) => {
          if (e.key === "Enter") { e.preventDefault(); add(draft); }
          if (e.key === "Backspace" && !draft && values.length) onChange(values.slice(0, -1));
        }}
        onBlur={() => add(draft)}
        className="min-w-[10rem] flex-1 border-0 p-1 text-sm focus:outline-none"
      />
    </div>
  );
}
