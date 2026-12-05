import { ArrowUp, ChevronLeft, FileText, Loader2, Paperclip, X } from "lucide-react";
import { Link } from "react-router-dom";
import { useRef, useState } from "react";

// Shared look for every page: one header, one set of buttons and fields, one composer.

export const btn = {
  primary: "inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-ink px-3.5 text-[13px] font-medium text-on-ink transition hover:bg-ink/90 disabled:opacity-50",
  ai: "inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-gradient-to-r from-fuchsia-500 to-indigo-500 px-3.5 text-[13px] font-medium text-white shadow-sm shadow-fuchsia-500/20 transition hover:from-fuchsia-600 hover:to-indigo-600 hover:shadow-md disabled:opacity-50",
  outline: "inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border border-slate-200 bg-surface px-3 text-[13px] font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50",
  ghost: "inline-flex h-9 items-center justify-center gap-1.5 rounded-lg px-3 text-[13px] font-medium text-slate-600 transition hover:bg-slate-100 hover:text-slate-900 disabled:opacity-50",
  danger: "inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-red-600 px-3.5 text-[13px] font-medium text-white transition hover:bg-red-600/90 disabled:opacity-50",
};
export const field = "w-full rounded-lg border border-slate-300 bg-surface px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 transition focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20";
export const card = "rounded-xl border border-slate-200 bg-surface";
export const label = "text-xs font-medium text-slate-600";

// Page frame: a header like Home's (icon, title, one line, actions on the right), then the content.
export function Page({ icon: Icon, title, subtitle, actions, back, width = "max-w-5xl", children }) {
  return (
    <div className="min-w-0">
      <header className="border-b border-slate-200 px-6 pb-4 pt-5">
        {back && (
          <div className={`mx-auto mb-2 ${width}`}>
            <Link to={back.to} className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 transition hover:text-slate-900">
              <ChevronLeft size={14} /> {back.label}
            </Link>
          </div>
        )}
        <div className={`mx-auto flex flex-wrap items-center gap-3 ${width}`}>
          {Icon && (
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-fuchsia-500/15 to-indigo-500/15 text-violet-600 dark:text-violet-300">
              <Icon size={18} />
            </span>
          )}
          <div className="min-w-0 flex-1">
            <h1 className="text-base font-semibold text-slate-900">{title}</h1>
            {subtitle && <p className="text-[13px] text-slate-500">{subtitle}</p>}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </div>
      </header>
      <div className={`mx-auto animate-fade-up px-6 py-6 ${width}`}>{children}</div>
    </div>
  );
}

export function Segmented({ options, value, onChange, size = "md" }) {
  return (
    <div className="inline-flex rounded-lg bg-slate-100 p-0.5" role="radiogroup">
      {options.map(([k, text]) => (
        <button key={k} type="button" role="radio" aria-checked={value === k} onClick={() => onChange(k)}
          className={`rounded-md font-medium transition ${size === "sm" ? "px-2.5 py-1 text-xs" : "px-3 py-1.5 text-[13px]"} ${value === k
            ? "bg-surface text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800"}`}>
          {text}
        </button>
      ))}
    </div>
  );
}

const EXT = {
  pdf: ["bg-red-50 text-red-600", "PDF"],
  docx: ["bg-sky-50 text-sky-600", "DOCX"],
};

export function FileChip({ name, onRemove, note }) {
  const ext = name.split(".").pop().toLowerCase();
  const [tone, tag] = EXT[ext] ?? ["bg-slate-100 text-slate-500", ext.toUpperCase()];
  return (
    <span className="inline-flex max-w-full animate-pop items-center gap-2 rounded-xl border border-slate-200 bg-surface py-1.5 pl-1.5 pr-2 shadow-sm">
      <span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${tone}`} title={tag}>
        <FileText size={15} />
      </span>
      <span className="min-w-0">
        <span className="block truncate text-[13px] font-medium text-slate-800">{name}</span>
        {note && <span className="block text-[11px] text-slate-400">{note}</span>}
      </span>
      {onRemove && (
        <button type="button" onClick={onRemove} aria-label={`Remove ${name}`}
          className="ml-1 rounded-md p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700">
          <X size={14} />
        </button>
      )}
    </span>
  );
}

const fileOk = (f) => f && /\.(pdf|docx)$/i.test(f.name) && f.size <= 5 * 1024 * 1024;

// A message-box style input: attached files as chips above, text inside, tools bottom left,
// a round send button bottom right. Drop a PDF/DOCX anywhere on it to attach.
export function Composer({
  value, onChange, placeholder, rows = 4, maxLength, files = [], onFile, tools, children,
  onSubmit, canSubmit, pending, submitLabel = "Go", hint, autoFocus,
}) {
  const [over, setOver] = useState(false);
  const [bad, setBad] = useState(false);
  const input = useRef(null);
  const take = (f) => { if (!f) return; if (fileOk(f)) { setBad(false); onFile?.(f); } else setBad(true); };
  return (
    <div>
      {files.length > 0 && <div className="mb-2 flex flex-wrap gap-2">{files.map((f) => <FileChip key={f.name} {...f} />)}</div>}
      <div
        onDragOver={(e) => { if (onFile) { e.preventDefault(); setOver(true); } }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { if (onFile) { e.preventDefault(); setOver(false); take(e.dataTransfer.files?.[0]); } }}
        className={`relative rounded-2xl border bg-surface shadow-sm transition focus-within:border-indigo-400 focus-within:ring-4 focus-within:ring-indigo-500/10 ${over
          ? "border-fuchsia-400 ring-4 ring-fuchsia-500/15" : "border-slate-200"}`}>
        {over && (
          <div className="pointer-events-none absolute inset-0 z-10 flex animate-fade-in items-center justify-center rounded-2xl bg-fuchsia-50/80 text-sm font-medium text-fuchsia-700 backdrop-blur-[1px]">
            Drop to attach
          </div>
        )}
        {onChange && (
          <textarea value={value} onChange={(e) => onChange(e.target.value)} rows={rows} maxLength={maxLength}
            placeholder={placeholder} autoFocus={autoFocus} aria-label={placeholder}
            className="block w-full resize-none rounded-t-2xl bg-transparent px-4 pt-4 text-sm leading-relaxed text-slate-900 placeholder:text-slate-400 focus:outline-none" />
        )}
        {children}
        <div className="flex items-center gap-1 px-2.5 pb-2.5 pt-1">
          {onFile && (
            <>
              <input ref={input} type="file" accept=".pdf,.docx" className="hidden"
                onChange={(e) => { take(e.target.files?.[0]); e.target.value = ""; }} />
              <ToolButton onClick={() => input.current?.click()} title="Attach a PDF or DOCX (max 5 MB)">
                <Paperclip size={17} strokeWidth={1.75} />
              </ToolButton>
            </>
          )}
          {tools}
          <span className="ml-auto mr-2 hidden text-xs text-slate-400 sm:inline">{bad ? <span className="text-red-600">PDF or DOCX under 5 MB only.</span> : hint}</span>
          <button type="button" onClick={onSubmit} disabled={!canSubmit || pending} aria-label={submitLabel} title={submitLabel}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-fuchsia-500 to-indigo-500 text-white shadow-md shadow-fuchsia-500/25 transition hover:scale-105 disabled:scale-100 disabled:from-slate-300 disabled:to-slate-300 disabled:shadow-none dark:disabled:from-slate-300 dark:disabled:to-slate-300">
            {pending ? <Loader2 size={17} className="animate-spin" /> : <ArrowUp size={18} strokeWidth={2.25} />}
          </button>
        </div>
      </div>
    </div>
  );
}

export function ToolButton({ children, title, onClick, active }) {
  return (
    <button type="button" onClick={onClick} title={title} aria-label={title} aria-pressed={active}
      className={`flex h-8 items-center gap-1.5 rounded-lg px-2 text-[13px] transition ${active
        ? "bg-indigo-50 font-medium text-indigo-700" : "text-slate-500 hover:bg-slate-100 hover:text-slate-800"}`}>
      {children}
    </button>
  );
}

// Empty state used across pages.
export function Empty({ icon: Icon, title, text, action }) {
  return (
    <div className="flex animate-fade-up flex-col items-center rounded-2xl border border-dashed border-slate-300 px-6 py-12 text-center">
      {Icon && (
        <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-fuchsia-500/15 to-indigo-500/15 text-violet-600 dark:text-violet-300">
          <Icon size={20} />
        </span>
      )}
      <p className="mt-3 text-sm font-medium text-slate-800">{title}</p>
      {text && <p className="mt-1 max-w-sm text-[13px] text-slate-500">{text}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
