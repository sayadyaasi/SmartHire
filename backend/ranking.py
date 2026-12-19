import json

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from backend.resume_parser import extract_skills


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
    required = list(dict.fromkeys(skill.strip() for skill in required_skills if skill.strip()))
    if not required:
        required = extract_skills(job_text)
    candidate_lookup = {skill.casefold(): skill for skill in candidate_skills}
    matched = [skill for skill in required if skill.casefold() in candidate_lookup]
    missing = [skill for skill in required if skill.casefold() not in candidate_lookup]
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
