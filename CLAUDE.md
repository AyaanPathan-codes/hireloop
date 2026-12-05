# GetTailrd (code name Hireloop): project guide

This file is read automatically by Claude Code. Keep it up to date when decisions change.

## 1. What we are building

A web app for students and freshers to:
- upload a resume (or fill it in as a form) and keep one structured profile
- save or paste a job, see how well they match, and see whether it is fresher-friendly or experienced
- get a tailored resume, 1 or 2 pages, as PDF or editable LaTeX
- be asked before any skill is added: skills they don't have are never added silently
- track applications on a kanban board, with follow-up reminders
- buy credits with Razorpay (UPI, cards, netbanking)

Out of scope for now: Chrome extension, AI mock interviews, college admin portal, monthly subscriptions. They come later.

Product name: **GetTailrd**, domain **gettailrd.com** (set once in `frontend/src/brand.js`). Folder, database and logger names keep the old code name `hireloop`. Logo: the "fitted pages" mark, drawn as SVG in `components/Brand.jsx` (theme-aware) and `public/favicon.svg`; the logo keeps its own blue `#0b5bd3`; the app accent stays the fuchsia-violet-indigo gradient (the user preferred it to a blue accent). Public pages: `/` (landing when signed out, the board when signed in) and `/privacy`.

## 2. Decisions (locked unless we change them)

| Area | Decision |
|---|---|
| Frontend | React + Vite, **JavaScript** (no TypeScript yet), Tailwind CSS, shadcn/ui, React Router, TanStack Query |
| Backend | **Python FastAPI**, SQLAlchemy 2.x, Alembic migrations, Pydantic v2 |
| Database | **PostgreSQL on Supabase** with pgvector and full-text search. One database for everything. |
| Auth | **Supabase Auth**: Google login (main button) and email OTP (6-digit code). The backend only verifies tokens. Auth emails go through **Resend as custom SMTP** in Supabase (the built-in sender is for testing, a few emails an hour). No LinkedIn, GitHub, password or SMS login for now. |
| File storage | Supabase Storage (uploaded resumes, generated PDFs, `.tex` files) |
| AI | One wrapper module `app/services/llm.py`; provider set by `LLM_PROVIDER`. **Testing now:** Qwen 3.5 4B via local Ollama (free). **Before launch:** switch to a hosted model (candidates: Claude Haiku 5.5, a GPT mini model); the user decides when. |
| Resume output | LaTeX templates, compiled with `pdflatex` in a sandbox. Engine already built in `resume_engine/`. |
| Payments | **Razorpay**: Orders, Checkout, webhooks. One-time credit packs only at launch. |
| Email | Resend (free tier) |
| Job sources | Adzuna API, public Greenhouse / Lever / Ashby boards, and jobs users paste themselves |
| Hosting | Frontend: Cloudflare Pages. Backend: Render (Docker, because LaTeX needs to be installed). DB, auth, storage: Supabase. |
| Monitoring | Sentry (errors), PostHog (usage) |

Never scrape LinkedIn or Naukri from the server. It breaks their terms and gets blocked.

## 3. System overview

```
React (Cloudflare Pages)
   │  REST JSON, Authorization: Bearer <Supabase JWT>
   ▼
FastAPI (Render, Docker)
   ├── routers   : auth, profile, resumes, jobs, matching, tailoring, applications, credits, payments
   ├── services  : llm, matching, experience_detector, resume_engine (LaTeX), job_fetcher,
   │               credits, razorpay, storage, email
   ├── workers   : background jobs (job fetcher, resume build, email), polled from a `jobs` table
   │
   ├──► PostgreSQL (Supabase): data, full-text search, pgvector, credit ledger, payments
   ├──► Supabase Storage: resume files and PDFs
   ├──► LLM API
   ├──► Razorpay API (create order) + Razorpay webhook (payment captured)
   └──► Resend (email)

Supabase Auth issues the JWT. The frontend uses the Supabase JS client to log in and sends the token to FastAPI.
FastAPI checks the token signature, then reads the user id from the `sub` claim.
```

## 4. Folder structure

```
hireloop/
├── CLAUDE.md                  this file
├── docs/                      extra notes (decisions, API examples)
├── frontend/                  React + Vite (JavaScript)
│   ├── src/
│   │   ├── main.jsx
│   │   ├── App.jsx            routes
│   │   ├── api/               one file per backend area (client.js, jobs.js, resumes.js, ...)
│   │   ├── auth/              Supabase client, login page, protected route
│   │   ├── pages/             Dashboard, Profile, Jobs, JobDetail, Tailor, Tracker, Credits, Settings
│   │   ├── components/        shared UI (buttons, cards, skill-check dialog, PDF preview)
│   │   └── hooks/             TanStack Query hooks
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── main.py            FastAPI app, router registration, CORS, error handlers
│   │   ├── core/              config.py (env vars), security.py (JWT verify), db.py (session), errors.py
│   │   ├── models/            SQLAlchemy tables, one file per area
│   │   ├── schemas/           Pydantic request and response models
│   │   ├── routers/           HTTP endpoints only, no business logic
│   │   ├── services/          all business logic lives here
│   │   │   ├── llm.py
│   │   │   ├── matching.py
│   │   │   ├── experience.py          fresher / experienced detection
│   │   │   ├── resume_engine/         copied from resume_engine/ (engine.py, templates/)
│   │   │   ├── job_fetcher.py
│   │   │   ├── credits.py
│   │   │   ├── razorpay_service.py
│   │   │   ├── storage.py
│   │   │   └── email.py
│   │   └── workers/           job runner loop and task handlers
│   ├── alembic/               migrations
│   ├── tests/                 pytest
│   ├── requirements.txt
│   └── Dockerfile
└── .env.example               variable names only, never real values
```

Rules:
- Routers stay thin. They validate input, call a service, return a schema.
- Services never import FastAPI objects.
- Frontend never talks to Supabase tables directly. Everything goes through FastAPI, so credit and payment rules can't be bypassed.

## 5. Database (one PostgreSQL)

All primary keys are `uuid`. Every table has `created_at timestamptz default now()`. Tables with user data have `user_id uuid` referencing `auth.users` (or `users.id`, see below).

**users**: `id` (same as Supabase auth user id), `email`, `full_name`, `plan` (`free` | `paid`), `created_at`

**profiles**: `user_id` (PK, FK users), `headline`, `phone`, `location`, `summary`, `years_experience numeric`, `experience_level` (`fresher` | `junior` | `mid` | `senior`, computed on the server), `country` (default `IN`), `coursework jsonb` (list of course names), `updated_at`

**profile_links**: `id`, `user_id`, `label` (LinkedIn, GitHub, LeetCode, Portfolio, Live demo, ...), `url`, `project_id` (nullable: null means a header link)

**education**: `id`, `user_id`, `degree`, `institution`, `score`, `start_date`, `end_date`

**experiences**: `id`, `user_id`, `role`, `company`, `location`, `start_date`, `end_date` (nullable = current), `sort_order`

**experience_bullets**: `id`, `experience_id`, `text`, `priority int` (0–100), `sort_order`

**projects**: `id`, `user_id`, `name`, `description`, `sort_order`

**project_bullets**: `id`, `project_id`, `text`, `priority int`, `sort_order`

**certifications**: `id`, `user_id`, `name`, `issuer`, `issued_on`, `url` (http(s) only), `sort_order`

**achievements**: `id`, `user_id`, `title`, `description`, `achieved_on`, `sort_order` (hackathons, ranks, awards, scholarships)

**positions** (positions of responsibility): `id`, `user_id`, `role`, `organization`, `start_date`, `end_date`, `description`, `sort_order`

**skills** (global master list): `id`, `name`, `normalized_name` (unique, lowercase, no dots or spaces: "reactjs" = "react.js" = "react"; rules and aliases in `services/skills.py`), `category`, `embedding vector(1536)` (added in step 5)

**user_skills**: `user_id`, `skill_id`, `source` (`resume` = on the user's resume or profile | `confirmed` | `declined`), `evidence` (where they used it: a project or internship id, or free text). Primary key: (`user_id`, `skill_id`). The profile form edits `resume` rows; saving it never removes `declined` rows or the evidence of `confirmed` ones. A resume import adds skills, never removes them.

**resumes**: `id`, `user_id`, `original_file_path` (`<user_id>/resumes/<id>.<ext>`, never the user's filename), `filename`, `parsed_json jsonb`, `status` (`parsing` | `ready` | `failed`), `error` (user-facing reason)

**jobs** (shared across users): `id`, `source` (`adzuna` | `greenhouse` | `lever` | `ashby` | `smartrecruiters` | `workday` | `manual`), `source_id` (manual: `<user_id>:<hash>`), `source_url`, `created_by` (manual jobs only: they are visible only to that user), `company`, `title`, `location`, `country` (default `IN`), `description`, `experience_min_years`, `experience_max_years`, `experience_label` (`fresher` | `junior` | `mid` | `senior` | `unknown`), `fit_warning` (text, nullable), `search_vector tsvector` (generated column + GIN index, Postgres only; not mapped in SQLAlchemy), `description_hash`, `analysis_status` (`new` = fetched, skills not read yet: reading starts when someone opens the job | `pending` | `ready` | `failed`: skill extraction by the `extract_job` task), `fetched_at`, `posted_at`, `closed_at` (set when the source stops listing the job; closed jobs are hidden from the list but open by link). Unique: (`source`, `source_id`).

**job_skills**: `job_id`, `skill_id`, `importance` (`required` | `nice_to_have`), `alt_group int` (nullable: skills with the same number are alternatives, e.g. "Java or Go"; any one meets the requirement). Primary key: (`job_id`, `skill_id`).

**job_analyses** (cache of the AI skill check per user and job): `user_id`, `job_id`, `profile_hash` (the result is valid only while the user's profile is unchanged), `status` (`pending` | `ready` | `failed`), `ai_matches jsonb` (`{skill_key: {status: have|ask|gap, evidence}}`, only for skills the rules couldn't place), `created_at`, `updated_at`. Unique: (`user_id`, `job_id`). have / ask / gap and the fit label are computed on read from the rules (`services/matching.py`: aliases such as OOPs = OOP, coursework, project and experience text, implied skills such as PostgreSQL -> SQL) plus this cache. The job list never starts the AI; opening a job does. Skill answers (`POST /skills/confirm`) don't change `profile_hash`: a confirmed skill counts as `have` (evidence "You confirmed: ..."), a declined one is a `gap` and is never sent to the AI or asked again.

**tailored_resumes**: `id`, `user_id`, `job_id` (null = general ATS resume), `template` (`classic`), `pages int` (1 or 2), `layout_json jsonb` (cut bullets, scores, changes, and `content`: the engine input the PDF is built from), `pdf_path`, `tex_path`, `files_until`, `status` (`building` | `ready` | `failed`), `error`, `created_at`. Generated PDF/.tex files are **not kept**: they are a cache deleted after `GENERATED_FILES_HOURS` (1) by the worker (`tailoring.cleanup_files`) and rebuilt from `content` on the next view or download (same file, no AI call). Uploaded resumes are kept.

**applications** (tracker): `id`, `user_id`, `job_id` (nullable for jobs the user types in manually), `company`, `title`, `status` (`saved` | `applied` | `interview` | `offer` | `rejected`), `applied_at`, `follow_up_at`, `notes`, `tailored_resume_id` (nullable), `updated_at`

**credit_ledger** (append-only): `id`, `user_id`, `amount int` (+ or −), `reason` (`signup_bonus` | `purchase` | `tailor_resume` | `refund` | `admin_adjust`), `ref_type`, `ref_id`, `balance_after int`, `created_at`. Unique on (`reason`, `ref_id`) for purchases and tailoring, so the same event can't be counted twice.

**plans**: `id`, `code` (`pack_50`, `pack_150`, ...), `name`, `credits`, `price_paise int` (store money in paise, never floats), `active bool`

**payments**: `id`, `user_id`, `plan_id`, `razorpay_order_id` (unique), `razorpay_payment_id` (unique, nullable), `amount_paise`, `status` (`created` | `paid` | `failed` | `refunded`), `raw_webhook jsonb`, `created_at`, `paid_at`

**background_jobs**: `id`, `type` (`parse_resume` | `extract_job` | `match_job` | `fetch_jobs` | `fetch_board` | `fetch_adzuna` | `build_resume` | `send_email` | `check_links`), `user_id` (nullable, owner: users can only read their own jobs), `payload jsonb`, `result jsonb`, `status` (`queued` | `running` | `done` | `failed`), `attempts int` (max 3, exponential backoff), `run_after timestamptz`, `last_error`

Credit balance is never stored as a number that gets edited. It is the sum of `credit_ledger.amount` for the user. Cache it in code if needed, but the ledger is the source of truth.

## 6. Core rules (must hold in code)

1. **Ask before adding a skill.** A skill the user doesn't have on their resume is never written to a resume unless they confirm it in the UI and say where they used it. Answers are stored in `user_skills`, so the question isn't asked again.
2. **No invented experience.** The LLM may rewrite and reorder existing bullets. It may not add a job, project, date or skill that isn't in the profile or in a confirmed `user_skills` row.
3. **Experience labels:** the rules come first (patterns like "0-2 years", "fresher", "trainee", "senior", "lead", "5+ years"). Call the LLM only when the description is vague. If the job says fresher but asks for 2+ years, set `fit_warning`.
4. **Fit labels for the user:** `Good fit`, `Stretch: worth applying`, `Not for you yet`. Compare the job's required years with `profiles.years_experience` and the matched skill share.
5. **Credits:** a tailoring costs 1 credit. Check the balance and deduct inside one database transaction, with a row lock (`SELECT ... FOR UPDATE`) on the user's ledger entries, so two requests can't spend the last credit twice.
6. **Free plan:** 3 tailored resumes per calendar month, plus the signup bonus of 5 credits. Limits are enforced on the server only.
7. **Money is in paise** (integers). Never trust a price sent from the browser; the server picks the price from `plans`.
8. **Payment credits are added only from the webhook** (or after a verified signature check). Credits are never added because the browser says so.
9. **Razorpay webhook** must verify the `X-Razorpay-Signature` header against the raw request body before reading the JSON. Handling is idempotent: the same event twice changes nothing.
10. **Links** must be `http(s)://` or `mailto:`. Never put personal data in URLs or logs.
11. **LaTeX safety:** all user text is escaped by `resume_engine`. Shell escape stays off. Each compile has a time limit and runs in a temp directory.
12. **Personal data:** resumes and ID uploads are only visible to their owner. Signed URLs for downloads expire within 10 minutes.

## 7. API endpoints (prefix `/api/v1`)

Auth: every endpoint except `/health` and `/webhooks/razorpay` needs `Authorization: Bearer <token>`.

**Profile**
- `GET /me`, `PATCH /me`
- `GET /profile`, `PUT /profile` (full profile in one request, which keeps the form simple)
- `GET /profile/missing-info` returns the prompts: `[{field, message, required}]`
- `POST /profile/check-links` runs the link check in the background and returns a job id

**Resumes (upload and parse)**
- `POST /resumes` (multipart PDF or DOCX) returns a `resume_id` and queues `parse_resume`
- `GET /resumes/{id}` (status and parsed data)
- `POST /resumes/{id}/apply-to-profile` copies parsed data into the profile tables

**Jobs**
- `GET /jobs?q=&city=&posted_within=&level=&source=mine|feed&internship=true&page=` (full-text search, filters; `city` is a group key from `jobs.CITIES` such as `delhi-ncr`; `posted_within` in days; open jobs only, newest first)
- Job feed: the worker queues `fetch_jobs` every `JOB_FETCH_INTERVAL_HOURS` (6). It fans out to one `fetch_board` task per company in `services/job_sources.py` (India-located jobs only) plus `fetch_adzuna` when the Adzuna keys are set (once a day, monthly call cap: the Adzuna trial is 25 calls total, so it is paused with `ADZUNA_MAX_CALLS_PER_MONTH=0`). SmartRecruiters and Workday need one request per job for the description: only new jobs are fetched in detail, capped per run (Workday: 40 calls, 2 s apart, using the site's India country filter). Darwinbox, Keka and Zoho Recruit career pages have no public data feed: users paste those links.
- `GET /jobs/{id}`
- `POST /jobs/manual` (paste a job description; a `manual` job is created)
- `POST /jobs/from-url` with `{url}`: reads Greenhouse / Lever / Ashby through their public APIs, other career pages through JSON-LD or page text. LinkedIn, Naukri, Indeed and Glassdoor are never fetched: the UI asks the user to copy the text, and the link is saved (canonical form) so the same job isn't added twice.
- `PATCH /jobs/{id}` with `{title, company, location}`: only for jobs the user added
- `POST /jobs/{id}/analyze` returns `{match_score, have, ask, gap, fit_label, fit_warning}`, using the cache in `job_analyses` when it's available

**Skill confirmation**
- `POST /skills/confirm` with `{skill, decision: "confirmed"|"declined", evidence}`. For `confirmed`, `evidence` is required.
- `GET /skills/answers` (confirmed and declined skills), `DELETE /skills/answers/{skill_id}` (undo: the question is asked again; `resume` skills are not touched). Shown on the Profile page as "Your skill answers".

**Tailoring**
- `POST /tailor` with `{job_id, pages: 1|2, template: "classic"}`. Checks the balance and free quota, deducts 1 credit, creates `tailored_resumes` with status `building`, and queues `build_resume`. Returns the id.
- `GET /tailor/{id}` (status, pages, the list of cut bullets)
- `POST /tailor/{id}/rebuild` (changed content, or a different page count, does not charge again if it's the same tailored resume within 24 hours)
- `GET /tailor/{id}/download?format=pdf|tex` returns a signed URL
- `POST /tailor/upload` (multipart: job_id, pages, file): tailor an uploaded PDF/DOCX for one job; the profile is not changed
- `DELETE /tailor/{id}`: delete a generated resume (soft: `deleted_at` set, files and content wiped, hidden everywhere; the row stays so it still counts toward the monthly free quota; an uploaded source file is kept)
- `GET /tailor/sources`: imported resumes and earlier uploads; `POST /tailor` takes `source: "resume:<id>"|"upload:<id>"` to reuse one (already read, no AI call)
- `POST /tailor/quick` (multipart: job_description optional, job_title, company, source or file, pages): the "ATS resume" page. A pasted description becomes a manual job (read inside the build if the worker hasn't yet); none = a general ATS-friendly resume (`tailored_resumes.job_id` null)
- `POST /ats/check` (paste or upload a resume, optional job description): ATS score with fixes, nothing stored. Scores use `services/ats.py` (rule-based, out of 100: with a job, keywords 35 and wording 10 plus 7 format and writing checks; without one, only format and writing: sections, contact, numbers, action verbs, bullet length, clear language, length). Each check returns `why`, `fix` and `examples` (the resume's own lines) so the UI can say why points were lost; bullets are read only from Experience and Projects sections. Job detail and tailored resumes carry `ats` / `ats_before` / `ats_after`
- Tailored resumes write each skill in the job's spelling when it is the same skill, add job skills the user has through another (Redis -> NoSQL), and record what changed in `layout_json.changes`. Page count suggestion: 2 for mid/senior jobs, jobs asking 3+ years, or users with 2+ years; else 1

**Referral message**
- `POST /jobs/{id}/referral-message` with `{recipient_name?, relation: alumni|friend|colleague|recruiter|stranger, channel: message|linkedin_note|email}` returns `{message, subject, limit, ai}`. Doesn't cost credits, not saved. `services/referral.py`: the AI gets only the user's matched skills and top lines; a draft with a number or job skill not in those facts, a placeholder, or over the limit (LinkedIn note 300 characters, else 80 words) is replaced by a plain template (`ai: false`), as is an AI failure.

**Applications (tracker)**
- `GET /applications`, `POST /applications`, `PATCH /applications/{id}`, `DELETE /applications/{id}`
- `POST /applications/{id}/mark-applied` sets `applied_at`, `follow_up_at = now + 7 days`, and status `applied`
- Built in step 7 (`services/applications.py`): one card per job per user (adding the same job again returns it, 200); typed-in jobs have `job_id` null plus `company`, `title`, optional `job_url` (http(s) only). Moving to `applied` sets `applied_at` and a follow-up 7 days later if not set; `offer`/`rejected` clear the follow-up. `tailored_resume_id` must be the user's own, not deleted. `GET /applications?job_id=` for the job page. `follow_up_due` is computed on read. Follow-ups show in the app (Tracker banner, nav badge); reminder emails come with Resend later.
- Frontend: the board is on Home `/` (`/tracker` redirects there), under a short intro about Hireloop (hideable); drag cards between stages, click to edit. Save / I applied on the job page, "I applied with this resume" on the resume page.
- UI theme: light / dark / system (sidebar switch, `src/theme.js`, saved per device). Dark mode remaps the slate and color scales in `index.css`, so pages use plain `slate-*` classes plus `bg-surface`, `bg-canvas`, `bg-ink` / `text-on-ink`; avoid `bg-white` and `bg-slate-900`. Root font size 15px (compact scale). Shared UI in `components/ui.jsx`: `Page` (header with icon, title, back link, actions), `btn.*`, `field`, `Segmented`, `Composer` (message-box input with file chips, used on ATS check and ATS resume), `Empty`. Animations are CSS only (`animate-fade-up`, `-grow`, `-scan`, `-pop` in `index.css`) and switch off with reduced motion.

**Credits and payments**
- `GET /credits` (balance, free quota left, last 20 entries)
- `GET /plans` (active packs, prices in rupees for display)
- `POST /payments/orders` with `{plan_code}` returns `{razorpay_order_id, amount_paise, currency, key_id}`
- `POST /payments/verify` with the Razorpay checkout response (order id, payment id, signature). Verifies the signature, but credits come from the webhook.
- `POST /webhooks/razorpay`: the source of truth. Verifies the signature, then marks the payment paid and adds credits in one transaction.

**Health**
- `GET /health`

Errors use one shape: `{"error": {"code": "INSUFFICIENT_CREDITS", "message": "...", "details": {}}}`.

## 8. AI pipeline

All LLM calls go through `services/llm.py`. It takes a prompt name, a version, and a JSON schema for the output, and validates the response with Pydantic. Invalid output is retried once, then the request fails with a clear message.

1. **Resume parsing** (`parse_resume` task): extract text (pdfplumber for PDF, python-docx for DOCX), then the LLM returns the profile JSON. Store it in `resumes.parsed_json`. The user reviews it before it's applied to the profile.
2. **Job skill extraction** (once per job, cached): skills with `required` / `nice_to_have`, plus the experience range.
3. **Job analysis** (per user and job, cached in `job_analyses`): skill matching uses normalized names first, then pgvector similarity above a threshold, then the LLM only for leftovers.
4. **Tailoring** (`build_resume` task): the LLM receives the profile, the job, and confirmed skills. It returns: which bullets to keep, a priority score for each bullet against this job, and rewritten bullets that keep the same facts. The engine then fits the result to 1 or 2 pages. Code checks every rewrite (`services/tailoring.py`, core rule 2): a rewrite that adds a number or a job skill the user doesn't have is dropped and the original bullet is used. If the AI is unavailable, the resume is built from the profile as it is. Free quota: `FREE_TAILORS_PER_MONTH` (3); failed builds don't count. Download links: Supabase signed URLs in production, HMAC-signed `/files/{token}` links locally, both 10 minutes.
5. **Referral message**: short, personal, under 80 words, no invented facts.

Prompts live in `backend/app/services/prompts/` as versioned files. Changing a prompt means bumping its version.

## 9. Razorpay flow (one-time credit packs)

1. User picks a pack. Frontend calls `POST /payments/orders`.
2. Backend creates a `payments` row with status `created` and calls Razorpay Orders API with the server-side price.
3. Frontend opens Razorpay Checkout with the `order_id` and `key_id` (public key only; the secret never leaves the server).
4. On success, frontend posts to `/payments/verify`. Backend checks the signature and shows "payment received, credits will appear shortly".
5. Razorpay sends `payment.captured`. The webhook handler: verifies signature, looks up the order, sets `status = paid`, `razorpay_payment_id`, inserts a `credit_ledger` row (`reason = purchase`, `ref_id = payment.id`), all in one transaction. Duplicate events are ignored by the unique constraint.
6. Refunds: a `payment.refunded` webhook inserts a negative ledger row and sets `status = refunded`.

Razorpay test mode is used until the business is verified and KYC is complete. Keep test and live keys in separate environment variables.

## 10. Environment variables (names only in `.env.example`)

```
APP_ENV=development
DATABASE_URL=
SUPABASE_URL=
SUPABASE_JWT_AUDIENCE=authenticated
SUPABASE_JWT_SECRET=          (or use JWKS URL, see note in security.py)
SUPABASE_SERVICE_ROLE_KEY=    backend only
SUPABASE_STORAGE_BUCKET=resumes
LLM_PROVIDER=ollama            ollama | openai_compat (OpenAI, Groq, OpenRouter, ...)
LLM_MODEL=qwen3.5:4b
LLM_BASE_URL=http://localhost:11434   openai_compat: include /v1
LLM_API_KEY=
LOCAL_STORAGE_DIR=.storage     used only when SUPABASE_SERVICE_ROLE_KEY is empty (dev)
ADZUNA_APP_ID=
ADZUNA_APP_KEY=
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
RAZORPAY_WEBHOOK_SECRET=
RESEND_API_KEY=
SENTRY_DSN=
FRONTEND_URL=http://localhost:5173
CORS_ORIGINS=http://localhost:5173
```

Frontend variables use the `VITE_` prefix (`VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_API_URL`, `VITE_RAZORPAY_KEY_ID`). The anon key is public by design; the service role key is never in the frontend.

## 11. Security checklist

- All queries filter by the authenticated `user_id`. Never trust a user id from the request body.
- Input validation with Pydantic on every endpoint. Max sizes: resume upload 5 MB, pasted job description 20,000 characters.
- Rate limits: login-related and tailoring endpoints per user (slowapi or a simple Postgres counter).
- CORS allows only `FRONTEND_URL`.
- Passwords are never stored by us (Supabase handles auth).
- Logs never contain resume text, tokens, or full payment payloads.
- Secrets only in environment variables. `.env` is in `.gitignore`.
- Supabase Row Level Security is enabled on every table, as a second layer, even though the backend is the main gate.

## 12. Deployment

- **Local:** Postgres via Supabase project (free), `uvicorn app.main:app --reload`, `npm run dev`.
- **Backend on Render:** Docker web service using `backend/Dockerfile` (includes LaTeX). Start with the smallest paid instance, because the free tier sleeps and loses its disk. Health check: `/api/v1/health`.
- **Worker:** runs as a thread inside the API (`RUN_WORKER_IN_API=true`, default), so one Render service is enough at launch. When load grows, set it to false and run `python -m app.workers.runner` as a second service.
- **Frontend on Cloudflare Pages:** build `npm run build`, output `dist/`.
- **Migrations:** `alembic upgrade head` runs as part of the deploy step, before the new version starts.
- **Staging:** a second Supabase project and Render service, used for Razorpay test mode and manual testing.

## 13. Build order

1. **Setup:** repos, linting, `.env.example`, Supabase project, FastAPI health check, React + Vite hello page, auth working end to end (login, token, `/me`).
2. **Profile:** tables and migrations, profile form (education, experience, projects, links), missing-info prompts, link check.
3. **Resume upload:** upload, `parse_resume` worker, review screen, apply to profile.
4. **Jobs:** manual paste, job list with full-text search, job detail, experience labels, fit labels.
5. **Matching and skill confirmation:** job analysis with cache, have / ask / gap, ask-first dialog, `user_skills`.
6. **Tailoring:** `resume_engine` integrated, `build_resume` worker, 1 and 2 page options, cut-bullet list, PDF and `.tex` download, free quota.
7. **Tracker:** kanban board, follow-up dates, referral message.
8. **Credits and Razorpay:** plans, order creation, verify, webhook, ledger, test mode end to end (including a duplicate webhook).
9. **Launch:** landing page, Sentry and PostHog, deploy, invite first 20 students from your college.

Each step should end with working, tested code before the next one starts.

## 13b. Country and currency (India first, US later)

**Now (India):**
- Currency is INR. Money is stored in paise (integers). Prices come from `plans`, never from the browser.
- Payments: Razorpay (UPI, cards, netbanking).
- Job sources: Adzuna (India), Indian company boards on Greenhouse/Lever.
- Labels: `fresher`, `junior`, `mid`, `senior`, based on years of experience as written in Indian job posts.
- Salary, if shown, in LPA.
- Resume template defaults: CGPA, internships and college projects near the top. No photo, date of birth or marital status fields.

**Designed for later (US), but not built now:**
- `profiles.country` and `jobs.country` (ISO codes, default `IN`). Code must not assume India.
- `plans.currency`. Money stays in minor units (paise now, cents later).
- A `PaymentProvider` interface. Razorpay is the India implementation. Stripe is planned as the US implementation.
- Resume templates selected by country. The US style is one page, no personal details, and labels like "entry level" and "new grad".
- Fresher-label mapping: "fresher" also matches "entry level", "new grad" and "associate" for US postings.

**Before the US launch (not part of the build now):**
- GST registration, checked with a chartered accountant.
- Privacy policy reviewed against India's DPDP Act 2023 and, for US users, state laws such as California's.
- US sales tax, handled through Stripe Tax.

Rule for all code until the US launch: do not hard-code `INR`, `IN` or `Rs`. Read them from the `country` and `currency` fields, with India as the default.

## 14. Working rules for Claude Code

- Make one small change at a time, and run the tests before moving on.
- Write a test for every business rule in section 6 (credits, skill confirmation, webhook idempotency, fit labels).
- Don't add a new library without saying why in the commit message.
- Ask before changing a decision in section 2.
- Use the `resume_engine/` code as-is in `backend/app/services/resume_engine/`. Change it only for a bug, and add a test.
- Resume engine changes so far (bugs, with tests in `tests/test_tailoring.py`): `compile_pdf` drops PATH entries that aren't folders (MiKTeX on Windows refuses to start otherwise) and reports a missing LaTeX log as `CompileError`.
- Local LaTeX: MiKTeX (`winget install MiKTeX.MiKTeX`, auto-install of packages on: `initexmf --set-config-value [MPM]AutoInstall=1`). Start the backend from a terminal opened after the install so `pdflatex` is on PATH.

## 15. Open items to confirm later

- Exact pricing of credit packs (suggestion: 50 credits ₹149, 150 credits ₹349, 400 credits ₹799; check margins after the first month of real usage)
- Company name, domain, and whether to register GST
- Which Adzuna countries to include at launch (suggestion: India only)
