import re
from collections.abc import Iterable

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from backend.resume_parser import SKILL_TERMS, extract_skills

_CANONICAL_SKILLS = {skill.casefold(): skill for skill in SKILL_TERMS}
_SKILL_ALIASES = {"rest apis": "rest api"}


def _skill_key(skill: str) -> str:
    value = re.sub(r"\s+", " ", skill).strip().casefold()
    return _SKILL_ALIASES.get(value, value)


def normalize_required_skills(skills: Iterable[str] | str) -> list[str]:
    """Split pasted skill lists and return canonical, de-duplicated requirement labels."""
    entries = [skills] if isinstance(skills, str) else skills
    normalized = []

    for entry in entries:
        if not isinstance(entry, str):
            continue
        value = entry.strip()
        if not value:
            continue
        value = re.sub(r"\bHTML\s*(?:/|and)\s*CSS\b", "HTML, CSS", value, flags=re.IGNORECASE)
        value = re.sub(r"\bGit\s+and\s+GitHub\b", "Git, GitHub", value, flags=re.IGNORECASE)
        value = re.sub(r"\bREST\s+APIs?\b", "REST API", value, flags=re.IGNORECASE)

        for line in value.splitlines():
            line = re.sub(r"^\s*(?:required\s+skills?|skills)\s*:\s*", "", line, flags=re.IGNORECASE)
            if not line.strip():
                continue
            line = re.sub(r"^\s*(?:[-*•▪◦‣]+|\d+[.)])\s*", "", line)
            parts = re.split(r"[,;|•▪◦‣]+|\s+[-–—]\s+", line)
            for part in parts:
                label = part.strip(" \t\r\n-–—•▪◦‣,;|")
                if not label:
                    continue
                key = _skill_key(label)
                canonical = _CANONICAL_SKILLS.get(key, label)
                if not any(_skill_key(existing) == key for existing in normalized):
                    normalized.append(canonical)

    return normalized


def rank_resume(resume_text: str, job_description: str, required_skills: list[str]) -> dict:
    """Calculate an explainable match score from actual resume and job text."""
    resume_text = resume_text.strip()
    job_text = job_description.strip()
    if not resume_text or not job_text:
        raise ValueError("Resume text and job description are required for ranking.")

    try:
        matrix = TfidfVectorizer(stop_words="english", ngram_range=(1, 2)).fit_transform([resume_text, job_text])
        similarity = float(cosine_similarity(matrix[0:1], matrix[1:2])[0][0])
    except ValueError:
        similarity = 0.0

    candidate_skills = extract_skills(resume_text)
    required = normalize_required_skills(required_skills)
    if not required:
        required = normalize_required_skills(extract_skills(job_text))
    candidate_lookup = {_skill_key(skill) for skill in candidate_skills}
    matched = [skill for skill in required if _skill_key(skill) in candidate_lookup]
    missing = [skill for skill in required if _skill_key(skill) not in candidate_lookup]
    coverage = len(matched) / len(required) if required else 0.0
    score = (0.65 * similarity + 0.35 * coverage) if required else similarity
    score_pct = round(max(0.0, min(100.0, score * 100)), 1)

    if score_pct >= 75:
        category = "shortlist_signal"
    elif score_pct >= 45:
        category = "review_required"
    else:
        category = "low_match"
    return {
        "score": score_pct,
        "similarity_score": round(similarity * 100, 1),
        "skill_coverage": round(coverage * 100, 1),
        "matched_skills": matched,
        "missing_skills": missing,
        "candidate_skills": candidate_skills,
        "category": category,
        "explanation": "AI match is decision support only; it does not determine the hiring status.",
    }
