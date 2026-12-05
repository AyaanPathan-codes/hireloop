"""Skill names: one canonical form so "React.js", "ReactJS" and "react" are the same skill (CLAUDE.md section 5)."""
import re

# Common short forms -> canonical normalized name.
ALIASES = {
    "js": "javascript", "ts": "typescript", "py": "python", "golang": "go",
    "postgres": "postgresql", "psql": "postgresql", "mongo": "mongodb", "k8s": "kubernetes",
    "ml": "machinelearning", "dl": "deeplearning", "aws": "amazonwebservices",
    "gcp": "googlecloud", "googlecloudplatform": "googlecloud", "tf": "tensorflow",
    "sklearn": "scikitlearn", "reactnative": "reactnative", "cpp": "c++", "csharp": "c#",
    # CS fundamentals as Indian resumes and job posts write them
    "oops": "oop", "objectorientedprogramming": "oop", "objectorientedprogrammingsystem": "oop",
    "objectorientedprogrammingsystems": "oop", "objectoriented": "oop", "objectorientedconcepts": "oop",
    "oopsconcepts": "oop", "oopconcepts": "oop",
    "datastructuresandalgorithms": "dsa", "datastructuresandalgorithm": "dsa", "datastructureandalgorithms": "dsa",
    "datastructureandalgorithm": "dsa", "datastructuresalgorithms": "dsa", "dsalgo": "dsa",
    "datastructure": "datastructures",
    "databasemanagementsystems": "dbms", "databasemanagementsystem": "dbms", "rdbms": "dbms",
    "os": "operatingsystems", "operatingsystem": "operatingsystems",
    "cn": "computernetworks", "computernetwork": "computernetworks", "computernetworking": "computernetworks",
    "ai": "artificialintelligence", "nlp": "naturallanguageprocessing", "genai": "generativeai",
    "rest": "restapi", "restapis": "restapi", "restful": "restapi", "restfulapi": "restapi", "restfulapis": "restapi",
    "html5": "html", "css3": "css", "msexcel": "excel", "microsoftexcel": "excel", "advancedexcel": "excel",
    "cicd": "cicd", "ci/cd": "cicd",
}

# Knowing the key skill shows the listed ones too (used only for matching, never added to a resume).
IMPLIES = {
    "dsa": {"datastructures", "algorithms"}, "datastructures": {"dsa"},
    "postgresql": {"sql", "dbms"}, "mysql": {"sql", "dbms"}, "sqlite": {"sql"}, "oracle": {"sql"},
    "springboot": {"spring", "java"}, "spring": {"java"}, "hibernate": {"java"},
    "django": {"python"}, "flask": {"python"}, "fastapi": {"python"}, "pandas": {"python"}, "numpy": {"python"},
    "react": {"javascript"}, "node": {"javascript"}, "express": {"javascript", "node"}, "next": {"react", "javascript"},
    "angular": {"typescript"}, "vue": {"javascript"}, "typescript": {"javascript"},
    "github": {"git"}, "gitlab": {"git"},
    "redis": {"nosql"}, "mongodb": {"nosql"}, "cassandra": {"nosql"}, "dynamodb": {"nosql"},
    "pytorch": {"python", "deeplearning", "machinelearning"}, "tensorflow": {"python", "deeplearning", "machinelearning"},
    "scikitlearn": {"python", "machinelearning"}, "deeplearning": {"machinelearning"},
    "amazonwebservices": {"cloud"}, "azure": {"cloud"}, "googlecloud": {"cloud"},
}


def normalize(name: str) -> str:
    raw = name.strip().lower().replace("&", "and")
    without_brackets = re.sub(r"\(.*?\)", "", raw).strip()  # "Object Oriented Programming (OOP)"
    n = re.sub(r"[\s.\-_/]+", "", without_brackets or raw)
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
