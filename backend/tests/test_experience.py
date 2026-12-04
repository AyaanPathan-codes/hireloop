"""Core rule 3: experience labels from rules, fit warning when 'fresher' asks for 2+ years."""
import pytest

from app.services.experience import detect, from_estimate

CASES = [
    ("Software Engineer", "We need 0-2 years of experience in Python.", 0, 2, "fresher"),
    ("Backend Developer", "Experience: 1 to 3 yrs", 1, 3, "junior"),
    ("SDE II", "Minimum 3 years of experience with Java", 3, None, "mid"),
    ("Data Engineer", "5+ years building pipelines", 5, None, "mid"),
    ("Platform Engineer", "8+ yrs of professional experience", 8, None, "senior"),
    ("Graduate Trainee - IT", "Join our campus hiring program.", 0, 1, "fresher"),
    ("Software Engineer", "Freshers welcome! B.Tech 2025/2026 batch.", 0, 1, "fresher"),
    ("Senior Frontend Engineer", "Own our design system.", None, None, "senior"),
    ("Junior Web Developer", "Build landing pages.", None, None, "junior"),
    ("Software Engineer", "Build great products with us.", None, None, "unknown"),
    ("Entry Level Analyst", "", 0, 1, "fresher"),  # US wording
]


@pytest.mark.parametrize("title,desc,lo,hi,label", CASES)
def test_rules(title, desc, lo, hi, label):
    info = detect(title, desc)
    assert (info.min_years, info.max_years, info.label) == (lo, hi, label)


def test_vague_only_when_nothing_found():
    assert detect("Software Engineer", "Build great products.").vague
    assert not detect("Software Engineer", "2+ years").vague


def test_fit_warning_when_fresher_post_asks_for_years():
    info = detect("Fresher Software Engineer", "Freshers can apply. Requires 3+ years of experience in React.")
    assert info.fit_warning and "3+" in info.fit_warning
    assert detect("Software Engineer", "Freshers can apply. 0-1 years.").fit_warning is None


def test_ignores_silly_numbers():
    assert detect("Engineer", "Company with 75 years of experience in steel").min_years is None


def test_llm_estimate_fallback():
    assert from_estimate(2, 4).label == "junior"
    assert from_estimate(None, None).label == "unknown"
    assert from_estimate(1, 0).max_years is None  # nonsense range is dropped
