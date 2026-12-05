# Backend image for Render (CLAUDE.md section 12): FastAPI + the worker thread + LaTeX for resume_engine.
FROM python:3.12-slim

# Minimal TeX Live: only what templates/classic.tex.j2 needs (titlesec, enumitem, lmodern, hyperref...).
RUN apt-get update && apt-get install -y --no-install-recommends \
        texlive-latex-base texlive-latex-recommended texlive-latex-extra \
        texlive-fonts-recommended lmodern \
    && rm -rf /var/lib/apt/lists/*

# Non-root, so LaTeX can never touch system files (core rule 11).
RUN useradd --create-home app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER app

# Smoke test at build time: the sample resume must compile.
RUN python -c "import json; from app.services.resume_engine import engine; \
r = engine.build_resume(json.load(open('tests/fixtures/engine_sample.json', encoding='utf-8')), 1); \
assert r.pdf.startswith(b'%PDF'), 'LaTeX smoke test failed'"

EXPOSE 8000
# Migrations run before start (CLAUDE.md section 12).
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
