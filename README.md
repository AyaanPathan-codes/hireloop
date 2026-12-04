# Hireloop

Tailored resumes you can defend, for any job you find.

Architecture, decisions and the build order are in `CLAUDE.md`. Claude Code reads it automatically.

## Step 1 (setup) to run locally

Backend (needs Python 3.12+ and a Supabase project for `DATABASE_URL`):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # fill in your Supabase values
uvicorn app.main:app --reload --port 8000
pytest -q
```

Frontend (needs Node 20+):

```bash
cd frontend
npm install
npm run dev                   # opens http://localhost:5173
```

The hello page should say "Backend connected" when both are running.

## Database and worker

```bash
cd backend
.venv/Scripts/alembic upgrade head        # create/update tables (run after every pull)
.venv/Scripts/python -m app.workers.runner   # background jobs (link check, later resume parsing)
```

`DATABASE_URL` must be the Supabase **Session pooler** string (user `postgres.<project-ref>`),
because the direct `db.<ref>.supabase.co` host is IPv6-only. URL-encode special characters in the password.

## Next

Step 3 of `CLAUDE.md`: resume upload and the `parse_resume` worker task.
