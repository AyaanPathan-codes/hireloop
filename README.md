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

## Next

Step 1 is done (login with Google or email code, token sent to FastAPI, `/me` verified). Copy `frontend/.env.example` to `frontend/.env` and fill in the Supabase URL and anon key.

Step 2 of `CLAUDE.md`: Alembic setup (`alembic init alembic`), then the profile tables.
