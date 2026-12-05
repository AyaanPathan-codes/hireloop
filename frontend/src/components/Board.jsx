import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Bookmark, CalendarDays, CircleX, FileText, MessageSquareText, MessagesSquare, Plus, Send, Trophy } from "lucide-react";
import { useState } from "react";
import { STATUSES, relativeDay, shortDate, updateApplication } from "../api/applications.js";
import Avatar from "./Avatar.jsx";

export const STAGE = {
  saved: { icon: Bookmark, color: "text-slate-500", empty: "Jobs you plan to apply to" },
  applied: { icon: Send, color: "text-indigo-500", empty: "Drop a card here once you apply" },
  interview: { icon: MessagesSquare, color: "text-amber-500", empty: "Interviews in progress" },
  offer: { icon: Trophy, color: "text-emerald-500", empty: "Offers land here" },
  rejected: { icon: CircleX, color: "text-rose-400", empty: "Closed applications" },
};

const chip = "inline-flex h-6 shrink-0 items-center gap-1 whitespace-nowrap rounded-md border px-1.5 text-xs";

function Card({ a, dragging, onOpen, onDragStart, onDragEnd }) {
  const late = a.follow_up_due;
  const when = late ? relativeDay(a.follow_up_at) : null;
  return (
    <li draggable onDragStart={(e) => onDragStart(e, a)} onDragEnd={onDragEnd} onClick={() => onOpen(a)}
      onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onOpen(a); } }}
      tabIndex={0} role="button" aria-label={`${a.title} at ${a.company}`}
      className={`relative cursor-pointer overflow-hidden rounded-lg border border-slate-200 bg-surface p-3.5 shadow-[0_1px_2px_rgba(16,24,40,0.04)] transition hover:border-slate-300 hover:shadow-md focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/40 ${dragging ? "opacity-40" : ""}`}>
      {late && <span className="absolute inset-x-0 top-0 h-0.5 bg-red-500" aria-hidden="true" />}
      <p className="line-clamp-2 text-sm font-medium leading-snug text-slate-900">{a.title}</p>
      <p className="mt-0.5 truncate text-[13px] text-slate-500">{a.company}{a.location ? ` · ${a.location}` : ""}</p>
      <div className="mt-3 flex flex-wrap items-center gap-1.5">
        {late ? (
          <span className={`${chip} border-red-100 bg-red-50 font-medium text-red-600`} title="Follow-up due">
            <CalendarDays size={12} /> {when === "today" ? "Today" : when.replace(" days ago", "d late").replace("yesterday", "1d late")}
          </span>
        ) : a.follow_up_at ? (
          <span className={`${chip} border-slate-200 text-slate-600`} title="Follow up on">
            <CalendarDays size={12} /> {shortDate(a.follow_up_at)}
          </span>
        ) : a.applied_at ? (
          <span className={`${chip} border-slate-200 text-slate-600`} title="Applied on">
            <CalendarDays size={12} /> {shortDate(a.applied_at)}
          </span>
        ) : null}
        {a.tailored_resume_id && (
          <span className={`${chip} border-slate-200 text-slate-600`} title="Tailored resume attached"><FileText size={12} /> Resume</span>
        )}
        {a.notes && <span className={`${chip} border-slate-200 text-slate-600`} title={a.notes.slice(0, 200)}><MessageSquareText size={12} /> Note</span>}
        <span className="ml-auto" title={a.company}><Avatar name={a.company} size={24} /></span>
      </div>
    </li>
  );
}

// Applications as columns by stage. Drag a card to another column to move it; click it to edit.
export default function Board({ apps, onOpen, onAdd }) {
  const qc = useQueryClient();
  const [drag, setDrag] = useState(null); // the card being dragged
  const [over, setOver] = useState(null); // the column it's over

  const move = useMutation({
    mutationFn: ({ a, status }) => updateApplication(a.id, { status }),
    onMutate: async ({ a, status }) => {  // move it right away; the server fills in the dates
      await qc.cancelQueries({ queryKey: ["applications"] });
      const before = qc.getQueryData(["applications"]);
      qc.setQueryData(["applications"], (old) => old?.map((x) => (x.id === a.id ? { ...x, status } : x)));
      return { before };
    },
    onError: (_e, _v, ctx) => qc.setQueryData(["applications"], ctx.before),
    onSettled: () => qc.invalidateQueries({ queryKey: ["applications"] }),
  });

  const start = (e, a) => { e.dataTransfer.setData("text/plain", a.id); e.dataTransfer.effectAllowed = "move"; setDrag(a); };
  const end = () => { setDrag(null); setOver(null); };
  const drop = (e, status) => {
    e.preventDefault();
    const a = apps.find((x) => x.id === e.dataTransfer.getData("text/plain"));
    if (a && a.status !== status) move.mutate({ a, status });
    end();
  };

  return (
    <div className="flex min-h-[calc(100vh-15.5rem)] gap-3 overflow-x-auto px-6 pb-6">
      {STATUSES.map(({ key, label }) => {
        const { icon: Icon, color, empty } = STAGE[key];
        const cards = apps.filter((a) => a.status === key);
        const target = drag && over === key && drag.status !== key;
        return (
          <section key={key} aria-label={label}
            onDragOver={(e) => { e.preventDefault(); if (over !== key) setOver(key); }}
            onDrop={(e) => drop(e, key)}
            className={`flex min-w-[15.5rem] flex-1 basis-0 flex-col lg:min-w-[12.5rem] rounded-xl bg-slate-50 p-2 ring-1 transition ${target ? "ring-indigo-300" : "ring-transparent"}`}>
            <header className="flex h-9 items-center gap-2 px-1.5">
              <Icon size={15} strokeWidth={2} className={color} />
              <h2 className="text-sm font-medium text-slate-800">{label}</h2>
              <span className="text-sm tabular-nums text-slate-400">{cards.length}</span>
              <button onClick={() => onAdd(key)} aria-label={`Add to ${label}`}
                className="ml-auto rounded-md p-1 text-slate-400 hover:bg-slate-200/70 hover:text-slate-700">
                <Plus size={16} />
              </button>
            </header>
            <ul className="mt-1 flex flex-1 flex-col gap-2">
              {target && <li className="h-[5.5rem] rounded-lg border border-dashed border-indigo-200 bg-indigo-50/50" aria-hidden="true" />}
              {cards.map((a) => (
                <Card key={a.id} a={a} dragging={drag?.id === a.id} onOpen={onOpen} onDragStart={start} onDragEnd={end} />
              ))}
              {cards.length === 0 && !target && (
                <li className="flex h-24 items-center justify-center rounded-lg border border-dashed border-slate-200 px-4 text-center text-xs text-slate-400">
                  {empty}
                </li>
              )}
            </ul>
          </section>
        );
      })}
    </div>
  );
}
