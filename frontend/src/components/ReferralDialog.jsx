import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { referralMessage } from "../api/applications.js";

const RELATIONS = [
  ["stranger", "Don't know them"],
  ["alumni", "Same college"],
  ["friend", "Friend"],
  ["colleague", "Worked together"],
  ["recruiter", "Recruiter / HR"],
];
const CHANNELS = [
  ["message", "LinkedIn message"],
  ["linkedin_note", "Connection note"],
  ["email", "Email"],
];

// Draft a short referral request for a job. Free and not saved: copy it and send it yourself.
export default function ReferralDialog({ job, onClose }) {
  const dialog = useRef(null);
  const [name, setName] = useState("");
  const [relation, setRelation] = useState("stranger");
  const [channel, setChannel] = useState("message");
  const [text, setText] = useState("");
  const [subject, setSubject] = useState("");
  const [copied, setCopied] = useState(false);
  useEffect(() => dialog.current?.showModal(), []);

  const write = useMutation({
    mutationFn: () => referralMessage(job.id, { recipient_name: name || null, relation, channel }),
    onSuccess: (r) => { setText(r.message); setSubject(r.subject || ""); setCopied(false); },
  });
  const copy = async () => {
    await navigator.clipboard.writeText(channel === "email" && subject ? `Subject: ${subject}\n\n${text}` : text);
    setCopied(true);
  };
  const words = text.trim() ? text.trim().split(/\s+/).length : 0;
  const tooLong = channel === "linkedin_note" ? text.length > 300 : words > 80;
  const field = "w-full rounded-lg border border-slate-300 bg-surface px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 transition focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20";
  const pill = (on) => `rounded-full border px-3 py-1 text-xs font-medium ${on
    ? "border-indigo-600 bg-indigo-50 text-indigo-700" : "border-slate-300 text-slate-600 hover:border-slate-400"}`;

  return (
    <dialog ref={dialog} onCancel={(e) => { e.preventDefault(); onClose(); }}
      className="w-[calc(100%-2rem)] max-w-lg rounded-2xl p-0 shadow-xl backdrop:bg-black/50">
      <div className="p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Ask for a referral</h2>
            <p className="text-sm text-slate-500">{job.title} · {job.company}</p>
          </div>
          <button onClick={onClose} aria-label="Close" className="rounded-md px-2 text-xl leading-none text-slate-400 hover:text-slate-700">×</button>
        </div>

        <div className="mt-4 space-y-3">
          <div>
            <label className="text-xs font-medium text-slate-600" htmlFor="ref-name">Their name (optional)</label>
            <input id="ref-name" value={name} maxLength={100} onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Priya Shah" className={`mt-1 ${field}`} />
          </div>
          <div>
            <p className="text-xs font-medium text-slate-600">How you know them</p>
            <div className="mt-1 flex flex-wrap gap-1.5">
              {RELATIONS.map(([k, l]) => <button key={k} type="button" onClick={() => setRelation(k)} className={pill(relation === k)}>{l}</button>)}
            </div>
          </div>
          <div>
            <p className="text-xs font-medium text-slate-600">Where you'll send it</p>
            <div className="mt-1 flex flex-wrap gap-1.5">
              {CHANNELS.map(([k, l]) => <button key={k} type="button" onClick={() => setChannel(k)} className={pill(channel === k)}>{l}</button>)}
            </div>
            {channel === "linkedin_note" && <p className="mt-1 text-xs text-slate-400">LinkedIn notes are limited to 300 characters.</p>}
          </div>
          <button onClick={() => write.mutate()} disabled={write.isPending}
            className="w-full rounded-lg bg-ink px-4 py-2 text-sm font-medium text-on-ink transition hover:bg-ink/90 disabled:opacity-50">
            {write.isPending ? "Writing..." : text ? "Write again" : "Write my message"}
          </button>
          {write.isError && <p className="text-sm text-red-600">{write.error.message}</p>}
        </div>

        {text && (
          <div className="mt-4 border-t border-slate-100 pt-4">
            {channel === "email" && (
              <input value={subject} onChange={(e) => setSubject(e.target.value)} aria-label="Subject"
                className={`mb-2 font-medium ${field}`} />
            )}
            <textarea value={text} onChange={(e) => { setText(e.target.value); setCopied(false); }} rows={7}
              aria-label="Message" className={field} />
            <div className="mt-1 flex items-center justify-between text-xs">
              <span className={tooLong ? "text-amber-700" : "text-slate-400"}>
                {channel === "linkedin_note" ? `${text.length}/300 characters` : `${words}/80 words`}
                {write.data && !write.data.ai && " · simple version (AI was busy)"}
              </span>
              <span className="text-slate-400">Edit it to sound like you.</span>
            </div>
            <button onClick={copy}
              className="mt-3 w-full rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
              {copied ? "Copied ✓" : "Copy message"}
            </button>
          </div>
        )}
      </div>
    </dialog>
  );
}
