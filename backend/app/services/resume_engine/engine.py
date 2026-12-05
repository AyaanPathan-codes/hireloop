"""
Resume engine: structured profile JSON  ->  LaTeX  ->  PDF that fits 1 or 2 pages.

Pieces the FastAPI backend will call:
  find_missing_info(profile)          -> prompts to show the user (links, dates, ...)
  build_resume(profile, max_pages=1)  -> PDF bytes, .tex source, page count, what was cut

Fit strategy (never shrinks the font):
  1. compile and count pages
  2. if too long: tighten spacing in small steps (down to readable minimums)
  3. still too long: drop the lowest-priority bullet (per job, priorities come from the AI;
     without them the last bullet of the longest entry goes), keeping at least 2 bullets per entry
  4. report every cut so the UI can offer "put it back"
"""
from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import jinja2
from pypdf import PdfReader

TEMPLATE_DIR = Path(__file__).parent / "templates"
LATEX_TIMEOUT_SECONDS = 20
MIN_BULLETS_PER_ENTRY = 2

# Spacing steps tried in order before cutting any content. Font size never changes.
LAYOUT_STEPS = [
    dict(margin_top="0.45in", margin_bottom="0.45in", margin_side="0.5in",
         section_gap="8pt", item_sep="1pt", entry_gap="4pt"),
    dict(margin_top="0.4in", margin_bottom="0.4in", margin_side="0.45in",
         section_gap="6pt", item_sep="0.5pt", entry_gap="3pt"),
    dict(margin_top="0.35in", margin_bottom="0.35in", margin_side="0.4in",
         section_gap="5pt", item_sep="0pt", entry_gap="2pt"),
]

# --------------------------------------------------------------------------------------
# Safety: escaping user text and validating links (prevents LaTeX injection)
# --------------------------------------------------------------------------------------
_LATEX_SPECIALS = {
    "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
    "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
    "<": r"\textless{}", ">": r"\textgreater{}",
}
_SPECIAL_RE = re.compile("|".join(re.escape(k) for k in _LATEX_SPECIALS))
_URL_RE = re.compile(r"^(https?://|mailto:)[^\s{}\\<>\"]+$")


# pdflatex (utf8 + T1) stops on characters it has no glyph for. AI text and text pasted from Word or
# websites often has them: narrow no-break spaces in "30 ms", non-breaking hyphens in "per-user", arrows.
_UNICODE_FIXES = {
    "\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u2007": " ", "\u2002": " ", "\u2003": " ",
    "\u200b": "", "\u200c": "", "\u200d": "", "\ufeff": "", "\u00ad": "",
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2212": "-", "\u2043": "-",
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'", "\u2032": "'",
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u2033": '"',
    "\u2026": "...", "\u2022": "-", "\u00b7": "-", "\u2192": "->", "\u2190": "<-", "\u21d2": "=>",
    "\u2264": "<=", "\u2265": ">=", "\u2248": "~", "\u00d7": "x", "\u20b9": "Rs. ", "\u2122": "(TM)",
}
_KEEP = set("\u2013\u2014")  # en and em dash: turned into -- and --- below


def _plain_chars(text: str) -> str:
    out = []
    for ch in text:
        ch = _UNICODE_FIXES.get(ch, ch)
        if len(ch) != 1 or ord(ch) < 0x180 or ch in _KEEP:  # ASCII, Latin-1 and Latin Extended-A are fine
            out.append(ch)
        else:  # anything else: its plain form if it has one ("e" for an accented e), else dropped
            out.append(unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode())
    return "".join(out)


def tex(text: str) -> str:
    """Escape user text for LaTeX. Supports **bold** markup inside bullets."""
    text = _plain_chars(str(text or "")).strip()
    out = _SPECIAL_RE.sub(lambda m: _LATEX_SPECIALS[m.group()], text)
    out = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", out)
    out = out.replace("--", "--{}")            # keep "--" literal, use "–" for ranges
    out = out.replace("–", "--").replace("—", "---")
    return out


def safe_url(url: str) -> str | None:
    url = (url or "").strip()
    if not _URL_RE.match(url):
        return None
    return url.replace("%", r"\%").replace("#", r"\#")


def link(url: str, label: str) -> str:
    u = safe_url(url)
    return rf"\link{{{u}}}{{{tex(label)}}}" if u else tex(label)


# --------------------------------------------------------------------------------------
# Missing-info prompts (shown to the user before generating)
# --------------------------------------------------------------------------------------
@dataclass
class Prompt:
    field: str
    message: str
    required: bool = False


def find_missing_info(p: dict) -> list[Prompt]:
    prompts: list[Prompt] = []
    h = p.get("header", {})
    for key in ("name", "email", "phone"):
        if not h.get(key):
            prompts.append(Prompt(f"header.{key}", f"Add your {key}.", required=True))
    labels = {l.get("label", "").lower() for l in h.get("links", [])}
    if "linkedin" not in labels:
        prompts.append(Prompt("header.links", "Add your LinkedIn profile link."))
    if "github" not in labels and _is_tech(p):
        prompts.append(Prompt("header.links", "Add your GitHub profile link (recruiters for tech roles look for it)."))

    for i, proj in enumerate(p.get("projects", [])):
        kinds = {l.get("label", "").lower() for l in proj.get("links", [])}
        name = proj.get("name", f"project {i+1}")
        if not kinds:
            prompts.append(Prompt(f"projects[{i}].links",
                                  f"Add a GitHub repo or live demo link for '{name}'."))
        elif not kinds & {"live", "demo", "live demo", "website"}:
            prompts.append(Prompt(f"projects[{i}].links",
                                  f"Is '{name}' deployed? Add a live demo link if it is."))

    for i, exp in enumerate(p.get("experience", [])):
        if not exp.get("start") or not exp.get("end"):
            prompts.append(Prompt(f"experience[{i}].dates",
                                  f"Add start and end dates for {exp.get('role', 'this role')}.",
                                  required=True))
    for i, edu in enumerate(p.get("education", [])):
        if not edu.get("end"):
            prompts.append(Prompt(f"education[{i}].end",
                                  f"Add the year you finished {edu.get('degree', 'this course')}.",
                                  required=True))
    return prompts


def check_links_online(p: dict, timeout: float = 5.0) -> list[Prompt]:
    """Optional: confirm every link actually opens (run as a background task in the app)."""
    bad = []
    urls = [l["url"] for l in p.get("header", {}).get("links", [])]
    for proj in p.get("projects", []):
        urls += [l["url"] for l in proj.get("links", [])]
    for url in urls:
        if not url.startswith("http"):
            continue
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
            urllib.request.urlopen(req, timeout=timeout)
        except Exception:
            bad.append(Prompt("links", f"This link didn't open, please check it: {url}"))
    return bad


def _is_tech(p: dict) -> bool:
    blob = json.dumps(p).lower()
    return any(w in blob for w in ("developer", "engineer", "python", "java", "react", "sql"))


# --------------------------------------------------------------------------------------
# Profile -> template context
# --------------------------------------------------------------------------------------
def _bullet_text(b) -> str:
    return b["text"] if isinstance(b, dict) else b


def _context(p: dict, layout: dict) -> dict:
    h = p["header"]
    contact = [tex(x) for x in (h.get("location"), h.get("phone")) if x]
    if h.get("email"):
        contact.append(link("mailto:" + h["email"], h["email"]))
    links = " \\,|\\, ".join(link(l["url"], l["label"]) for l in h.get("links", []))

    sections = []
    for key in p.get("section_order", ["summary", "skills", "experience", "projects",
                                       "education", "achievements"]):
        title = tex(p.get("section_titles", {}).get(key, _DEFAULT_TITLES[key]))
        if key == "summary" and p.get("summary"):
            sections.append(dict(kind="summary", title=title, text=tex(p["summary"])))
        elif key == "skills" and p.get("skills"):
            rows = [dict(label=tex(r["label"]), value=tex(", ".join(r["items"])))
                    for r in p["skills"] if r.get("items")]
            sections.append(dict(kind="skills", title=title, rows=rows))
        elif key == "experience" and p.get("experience"):
            items = [dict(title=tex(e["role"]),
                          subtitle=tex(", ".join(x for x in (e.get("company"), e.get("location")) if x)),
                          right=tex(f"{e.get('start', '')} – {e.get('end', '')}"),
                          bullets=[tex(_bullet_text(b)) for b in e.get("bullets", [])])
                     for e in p["experience"]]
            sections.append(dict(kind="entries", title=title, entries=items))
        elif key == "projects" and p.get("projects"):
            items = []
            for pr in p["projects"]:
                right = " \\,|\\, ".join(link(l["url"], l["label"]) for l in pr.get("links", []))
                items.append(dict(title=tex(pr["name"]),
                                  subtitle=tex(", ".join(pr.get("tech", []))),
                                  right=right,
                                  bullets=[tex(_bullet_text(b)) for b in pr.get("bullets", [])]))
            sections.append(dict(kind="entries", title=title, entries=items))
        elif key == "education" and p.get("education"):
            items = []
            for e in p["education"]:
                sub = [x for x in (e.get("institution"), e.get("score")) if x]
                items.append(dict(title=tex(e["degree"]),
                                  subtitle=" \\,|\\, ".join(tex(x) for x in sub),
                                  right=tex(e.get("end", ""))))
            sections.append(dict(kind="education", title=title, entries=items))
        elif key == "achievements" and p.get("achievements"):
            sections.append(dict(kind="list", title=title,
                                 bullets=[tex(_bullet_text(b)) for b in p["achievements"]]))

    return dict(h=dict(name=tex(h["name"]), headline=tex(h.get("headline", "")),
                       contact_line=" \\,|\\, ".join(contact), links=links),
                sections=sections, layout=layout)


_DEFAULT_TITLES = dict(summary="Summary", skills="Technical Skills", experience="Experience",
                       projects="Projects", education="Education",
                       achievements="Certifications & Achievements")

_env = jinja2.Environment(
    loader=jinja2.FileSystemLoader(TEMPLATE_DIR),
    variable_start_string="(((", variable_end_string=")))",
    block_start_string="((*", block_end_string="*))",
    comment_start_string="((#", comment_end_string="#))",
    trim_blocks=True, lstrip_blocks=True, autoescape=False, undefined=jinja2.StrictUndefined,
)


def render_tex(profile: dict, layout: dict, template: str = "classic") -> str:
    return _env.get_template(f"{template}.tex.j2").render(**_context(profile, layout))


# --------------------------------------------------------------------------------------
# Compiling (sandboxed) and fitting
# --------------------------------------------------------------------------------------
class CompileError(RuntimeError):
    pass


def compile_pdf(tex_source: str) -> bytes:
    """Compile with shell-escape off, file access restricted to the temp dir, and a time limit."""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "resume.tex").write_text(tex_source, encoding="utf-8")
        env = {**os.environ, "openin_any": "p", "openout_any": "p", "shell_escape": "f",
               # MiKTeX (Windows) refuses to start if PATH lists a file instead of a folder.
               "PATH": os.pathsep.join(d for d in os.environ.get("PATH", "").split(os.pathsep) if os.path.isdir(d))}
        cmd = ["pdflatex", "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error",
               "resume.tex"]
        try:
            res = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True,
                                 timeout=LATEX_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired as e:
            raise CompileError("LaTeX took too long") from e
        pdf = Path(tmp) / "resume.pdf"
        if res.returncode != 0 or not pdf.exists():
            log_file = Path(tmp) / "resume.log"
            log = log_file.read_text(errors="ignore")[-2000:] if log_file.exists() else ""
            raise CompileError(log or res.stderr.decode(errors="ignore")[-2000:] or "LaTeX did not start")
        return pdf.read_bytes()


def count_pages(pdf: bytes) -> int:
    import io
    return len(PdfReader(io.BytesIO(pdf)).pages)


def _last_page_chars(pdf: bytes) -> int:
    import io
    return len((PdfReader(io.BytesIO(pdf)).pages[-1].extract_text() or "").strip())


@dataclass
class BuildResult:
    pdf: bytes
    tex: str
    pages: int
    fits: bool
    layout_step: int
    removed: list[str] = field(default_factory=list)
    warning: str | None = None


def _drop_one_bullet(p: dict) -> str | None:
    """Remove the least important bullet. Returns a description of the cut, or None."""
    candidates = []
    for sec in ("projects", "experience"):        # cut projects before experience on ties
        for i, item in enumerate(p.get(sec, [])):
            bullets = item.get("bullets", [])
            if len(bullets) <= MIN_BULLETS_PER_ENTRY:
                continue
            for j, b in enumerate(bullets):
                prio = b.get("priority", 50) if isinstance(b, dict) else 50
                # lower priority first, then longer entries first, then later bullets first
                candidates.append((prio, -len(bullets), -j, sec, i, j))
    if not candidates:
        return None
    _, _, _, sec, i, j = min(candidates)
    item = p[sec][i]
    removed = item["bullets"].pop(j)
    name = item.get("name") or item.get("role")
    return f"{name}: {_bullet_text(removed)}"


def build_resume(profile: dict, max_pages: int = 1, template: str = "classic") -> BuildResult:
    p = copy.deepcopy(profile)
    removed: list[str] = []
    step = 0
    while True:
        src = render_tex(p, LAYOUT_STEPS[step], template)
        pdf = compile_pdf(src)
        pages = count_pages(pdf)
        if pages <= max_pages:
            warning = None
            if pages > 1 and _last_page_chars(pdf) < 600:
                warning = "The last page is nearly empty. A 1-page resume will look stronger."
            return BuildResult(pdf, src, pages, True, step, removed, warning)
        if step < len(LAYOUT_STEPS) - 1:        # 1) tighten spacing a little
            step += 1
            continue
        cut = _drop_one_bullet(p)               # 2) then cut the least relevant bullet
        if cut is None:
            return BuildResult(pdf, src, pages, False, step, removed)
        removed.append(cut)


# --------------------------------------------------------------------------------------
# CLI for local testing:  python engine.py samples/ayaan.json --pages 1 --out output/ayaan
# --------------------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("profile")
    ap.add_argument("--pages", type=int, default=1, choices=[1, 2])
    ap.add_argument("--out", default="output/resume")
    ap.add_argument("--template", default="classic")
    a = ap.parse_args()

    if not shutil.which("pdflatex"):
        sys.exit("pdflatex not found. Install TeX Live (or use the Docker image).")
    prof = json.loads(Path(a.profile).read_text(encoding="utf-8"))

    for pr in find_missing_info(prof):
        print(("REQUIRED " if pr.required else "suggest  ") + pr.message)

    r = build_resume(prof, a.pages, a.template)
    Path(a.out + ".pdf").write_bytes(r.pdf)
    Path(a.out + ".tex").write_text(r.tex, encoding="utf-8")
    print(f"\npages={r.pages} fits={r.fits} spacing_step={r.layout_step}")
    if r.warning:
        print("warning:", r.warning)
    for c in r.removed:
        print("  cut:", c)
