// Initials on a calm color picked from the name, so the same person or company always gets the same color.
const COLORS = [
  "bg-indigo-100 text-indigo-700", "bg-emerald-100 text-emerald-700", "bg-amber-100 text-amber-800",
  "bg-rose-100 text-rose-700", "bg-sky-100 text-sky-700", "bg-violet-100 text-violet-700",
  "bg-teal-100 text-teal-700", "bg-orange-100 text-orange-700",
];

export const initials = (name) => {
  const words = (name || "").replace(/@.*/, "").split(/[\s._-]+/).filter(Boolean);
  return ((words[0]?.[0] || "?") + (words.length > 1 ? words[words.length - 1][0] : "")).toUpperCase();
};

export default function Avatar({ name, size = 28, square = false }) {
  let h = 0;
  for (const c of name || "") h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return (
    <span aria-hidden="true" style={{ width: size, height: size, fontSize: size * 0.38 }}
      className={`inline-flex shrink-0 items-center justify-center font-semibold ${square ? "rounded-md" : "rounded-full"} ${COLORS[h % COLORS.length]}`}>
      {initials(name)}
    </span>
  );
}
