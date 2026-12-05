import { BRAND } from "../brand.js";

// The GetTailrd mark ("fitted pages"): a page fitted over another, a stitched seam and a check.
// Colors follow the theme: a pale blue page on light backgrounds, a light grey one on dark.
export function LogoIcon({ size = 28, className = "" }) {
  return (
    <svg width={size} height={size} viewBox="0 0 512 512" className={`shrink-0 ${className}`} role="img" aria-label={BRAND.name}>
      <rect x="57" y="105" width="233" height="335" rx="38" fill="none" strokeWidth="20" className="stroke-[#9aa0a6] dark:stroke-[#8f9190]" />
      <rect x="184" y="56" width="272" height="367" rx="30" className="fill-[#e8eefa] dark:fill-[#e4e4e4]" />
      <g stroke="#0b5bd3" strokeWidth="18" strokeLinecap="round">
        {[[104, 122], [160, 179], [216, 235], [272, 291], [329, 348]].map(([a, b]) => <line key={a} x1="224" y1={a} x2="224" y2={b} />)}
      </g>
      <g stroke="#474a4a" strokeWidth="22" strokeLinecap="round">
        <line x1="274" y1="131" x2="381" y2="131" />
        <line x1="274" y1="187" x2="405" y2="187" />
        <line x1="274" y1="243" x2="350" y2="243" />
      </g>
      <polyline points="272,327 304,358 377,277" fill="none" stroke="#0b5bd3" strokeWidth="30" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

// Icon plus the wordmark: "Get" light, "Tailrd" bold, as in the logo.
export function Logo({ size = 28, className = "", textClass = "text-[17px]", iconOnly = false }) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <LogoIcon size={size} />
      {!iconOnly && (
        <span className={`tracking-tight ${textClass}`}>
          <span className="font-normal text-slate-500">Get</span><span className="font-extrabold text-slate-900">Tailrd</span>
        </span>
      )}
    </span>
  );
}
