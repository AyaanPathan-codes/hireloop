import { Link } from "react-router-dom";
import { BRAND } from "../brand.js";
import { PublicFooter, PublicNav } from "./Landing.jsx";

const UPDATED = "5 December 2026";

const SECTIONS = [
  ["Who we are", <>
    <p>{BRAND.name} ({BRAND.domain}) helps students and freshers tailor their resume to a job, check it the way an
      applicant tracking system (ATS) would, and track their applications. This policy explains what we collect, why,
      who helps us run the service, and the choices you have.</p>
    <p>Questions or requests: <Mail /></p>
  </>],
  ["What we collect", <ul>
    <li><b>Account:</b> your email address. If you sign in with Google, also your name and profile picture from your Google account.</li>
    <li><b>Your resume and profile:</b> files you upload (PDF or DOCX), the text we read from them, and what you add or edit in your profile: education, experience, projects, skills, links, certifications and achievements.</li>
    <li><b>Skill answers:</b> skills you confirm or decline, and where you say you used them.</li>
    <li><b>Jobs:</b> job links and descriptions you paste, and jobs you save.</li>
    <li><b>Tailored resumes:</b> the content of resumes we make for you and their ATS scores. The PDF and LaTeX files themselves are deleted within about an hour and rebuilt from that content when you open or download one again.</li>
    <li><b>Applications:</b> the cards on your board: company, job title, stage, dates, notes and links.</li>
    <li><b>Payments</b> (when paid plans start): the plan you bought and payment status. Card, UPI and bank details go straight to our payment provider; we never see or store them.</li>
    <li><b>Technical data:</b> basic server logs (time, page, error) to keep the service working. Our logs never contain your resume text.</li>
  </ul>],
  ["What we don't keep", <ul>
    <li>Text or files you put into the <b>ATS check</b> are read once to score them and are not saved.</li>
    <li>Referral messages we draft for you are not saved.</li>
  </ul>],
  ["How we use your information", <>
    <p>Only to run {BRAND.name} for you: to read your resume, match it with jobs, write and score tailored resumes,
      show your board and remind you to follow up, and to sign you in and keep your account secure.</p>
    <p>We do <b>not</b> sell your data, use it for advertising, or show your resume to employers or anyone else.</p>
  </>],
  ["Google sign-in", <>
    <p>If you choose “Continue with Google”, we receive only your basic profile: name, email address and profile
      picture. We use them only to create and sign in to your account. We don't ask for access to your Gmail, Drive,
      contacts or anything else in your Google account.</p>
    <p>{BRAND.name}'s use and transfer of information received from Google APIs adheres to the{" "}
      <a href="https://developers.google.com/terms/api-services-user-data-policy" target="_blank" rel="noopener noreferrer">Google API Services User Data Policy</a>,
      including the Limited Use requirements.</p>
  </>],
  ["AI processing", <p>
    To read your resume and job descriptions and to suggest rewrites, we send the text that's needed for that task
    to an AI model provider. We send it only to get the result back for you, and the provider handles it under its
    business terms for API use. Code checks every AI rewrite, and anything that adds a fact, number or skill that
    isn't yours is thrown away.
  </p>],
  ["Who helps us run the service", <>
    <p>These providers process data on our behalf, only as needed for their part:</p>
    <ul>
      <li><b>Supabase:</b> sign-in, database and file storage.</li>
      <li><b>Groq:</b> the AI model that reads and rewrites text.</li>
      <li><b>Resend:</b> sending sign-in codes and reminder emails.</li>
      <li><b>Cloudflare and Render:</b> hosting the website and the server.</li>
      <li><b>Razorpay:</b> payments, when paid plans start.</li>
    </ul>
    <p>Some of them store or process data outside India. We may also share information if the law requires it.</p>
  </>],
  ["How long we keep it", <ul>
    <li>Your account data stays while your account is open.</li>
    <li>Generated PDF and LaTeX files are deleted within about an hour (we rebuild them when you need them).</li>
    <li>If you ask us to delete your account, we delete your data within 30 days, except what the law requires us to
      keep (such as payment records). Backups are cleared on their normal schedule.</li>
  </ul>],
  ["Your rights", <>
    <p>You can see and edit your profile in the app at any time. You can also ask us to give you a copy of your
      data, correct it, or delete your account. Write to <Mail /> from the email on your account; we reply within 30 days.
      These rights include those under India's Digital Personal Data Protection Act, 2023.</p>
  </>],
  ["Security", <ul>
    <li>All traffic is encrypted (HTTPS).</li>
    <li>Your resume and files are visible only to you; every request is checked against your account.</li>
    <li>Download links for your files expire within 10 minutes.</li>
  </ul>],
  ["Cookies and local storage", <p>
    We use your browser's storage to keep you signed in and to remember small choices such as light or dark theme.
    We don't use advertising or tracking cookies.
  </p>],
  ["Age", <p>{BRAND.name} is meant for people aged 18 and over.</p>],
  ["Changes", <p>
    If we change this policy, we'll update the date at the top, and tell you in the app or by email for important changes.
  </p>],
  ["Contact and grievances", <p>
    For any question, request or complaint about your data, write to our grievance contact at <Mail />.
  </p>],
];

function Mail() {
  return <a href={`mailto:${BRAND.privacyEmail}`}>{BRAND.privacyEmail}</a>;
}

export default function Privacy() {
  return (
    <div className="min-h-screen bg-surface font-sans text-slate-800">
      <PublicNav />
      <main className="mx-auto max-w-3xl animate-fade-up px-6 py-14">
        <p className="text-xs font-semibold uppercase tracking-wider text-violet-600">Legal</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900">Privacy policy</h1>
        <p className="mt-2 text-sm text-slate-500">Last updated {UPDATED}</p>

        <nav className="mt-8 rounded-2xl border border-slate-200 bg-slate-50 p-5" aria-label="On this page">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">On this page</p>
          <ol className="mt-2 grid gap-x-6 gap-y-1 text-[13px] sm:grid-cols-2">
            {SECTIONS.map(([t], i) => (
              <li key={t}><a href={`#s${i + 1}`} className="text-slate-600 hover:text-violet-700">{i + 1}. {t}</a></li>
            ))}
          </ol>
        </nav>

        <div className="mt-10 space-y-10 text-[14px] leading-relaxed text-slate-600 [&_a]:font-medium [&_a]:text-violet-700 [&_a:hover]:underline [&_b]:font-semibold [&_b]:text-slate-800 [&_li]:mt-1.5 [&_p+p]:mt-3 [&_p+ul]:mt-3 [&_ul+p]:mt-3 [&_ul]:list-disc [&_ul]:pl-5">
          {SECTIONS.map(([title, body], i) => (
            <section key={title} id={`s${i + 1}`} className="scroll-mt-20">
              <h2 className="mb-3 text-lg font-semibold tracking-tight text-slate-900">{i + 1}. {title}</h2>
              {body}
            </section>
          ))}
        </div>
        <p className="mt-12 border-t border-slate-200 pt-6 text-[13px] text-slate-500">
          Back to <Link to="/" className="font-medium text-violet-700 hover:underline">{BRAND.name}</Link>
        </p>
      </main>
      <PublicFooter />
    </div>
  );
}
