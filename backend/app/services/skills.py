"""Skill names: one canonical form so "React.js", "ReactJS" and "react" are the same skill (CLAUDE.md section 5)."""
import re

# Common short forms -> canonical normalized name.
ALIASES = {
    "js": "javascript", "ts": "typescript", "py": "python", "golang": "go",
    "postgres": "postgresql", "psql": "postgresql", "mongo": "mongodb", "k8s": "kubernetes",
    "ml": "machinelearning", "dl": "deeplearning", "aws": "amazonwebservices",
    "gcp": "googlecloud", "googlecloudplatform": "googlecloud", "tf": "tensorflow",
    "sklearn": "scikitlearn", "reactnative": "reactnative", "cpp": "c++", "csharp": "c#",
}


def normalize(name: str) -> str:
    n = re.sub(r"[\s.\-_/]+", "", name.strip().lower())
    if len(n) > 4 and n.endswith("js"):  # "reactjs" -> "react", "nodejs" -> "node"
        n = n[:-2]
    return ALIASES.get(n, n)


def clean_list(names: list[str], limit: int = 100) -> list[str]:
    """Trim, drop empties and duplicates by normalized name; keep the first spelling seen."""
    seen, out = set(), []
    for raw in names:
        name = " ".join((raw or "").split())[:60]
        key = normalize(name) if name else ""
        if key and key not in seen:
            seen.add(key)
            out.append(name)
    return out[:limit]
