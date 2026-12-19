import re


def answer_recruiter_question(db, recruiter_id: str, question: str) -> str:
    """Answer supported questions only from the authenticated recruiter's indexed records."""
    normalized = question.casefold()
    applications = db.applications.list_for_recruiter(recruiter_id)

    if "how many" in normalized and ("resume" in normalized or "upload" in normalized):
        count = sum(int(item.get("resume_count", 0)) for item in applications)
        return f"There {'is' if count == 1 else 'are'} {count} uploaded resume{'s' if count != 1 else ''} in your workspace."

    if ("shortlist" in normalized or "short-listed" in normalized) and ("how many" in normalized or "count" in normalized):
        count = sum(1 for item in applications if item.get("status") == "shortlisted")
        return f"{count} candidate{'s are' if count != 1 else ' is'} shortlisted in your workspace."

    job_filter = [
        job for job in db.jobs.list_for_recruiter(recruiter_id)
        if job.get("title", "").casefold() in normalized
    ]
    candidates = [
        item for item in applications
        if not job_filter or item.get("job_id") == job_filter[0]["job_id"]
    ]

    if "highest" in normalized or "top" in normalized:
        rows = [item for item in candidates if (item.get("analysis") or {}).get("score") is not None]
        if not rows:
            return "There are no analyzed resumes for your jobs yet."
        application = max(rows, key=lambda item: float(item["analysis"]["score"]))
        job = db.jobs.get(application.get("job_id", ""))
        score = float(application["analysis"]["score"])
        return f"{application.get('name', 'Candidate')} has the highest match at {score:.1f}% for {job['title'] if job else 'the selected job'}."

    missing_match = re.search(r"missing\s+([a-z0-9+#. -]+?)(?:\s+skills|\?|$)", question, flags=re.IGNORECASE)
    if missing_match:
        skill = missing_match.group(1).strip(" .")
        matches = []
        for item in candidates:
            analysis = item.get("analysis") or {}
            match = next(
                (entry for entry in analysis.get("missing_skills", []) if skill.casefold() in entry.casefold()),
                None,
            )
            if match:
                job = db.jobs.get(item.get("job_id", ""))
                matches.append(f"{match}: {item.get('name', 'Candidate')} ({job['title'] if job else 'Job'}, {float(analysis['score']):.1f}%)")
        return f"Candidates missing {skill}: {', '.join(matches)}." if matches else f"No analyzed candidates are recorded as missing {skill}."

    score_match = re.search(r"(?:above|over|greater than)\s+(\d{1,3})\s*%?", normalized)
    if score_match and ("score" in normalized or "candidate" in normalized):
        threshold = min(100, int(score_match.group(1)))
        matches = []
        for item in candidates:
            analysis = item.get("analysis") or {}
            if analysis.get("score") is not None and float(analysis["score"]) > threshold:
                job = db.jobs.get(item.get("job_id", ""))
                matches.append(f"{item.get('name', 'Candidate')} ({float(analysis['score']):.1f}%, {job['title'] if job else 'Job'})")
        return f"Candidates scoring above {threshold}%: {', '.join(matches)}." if matches else f"No candidates currently score above {threshold}%."

    skill_match = re.search(r"(?:with|have|has)\s+([a-z0-9+#. -]+?)(?:\s+skills|\?|$)", normalized)
    if skill_match and ("skill" in normalized or "candidate" in normalized):
        skill = skill_match.group(1).strip(" .")
        matches = [
            item.get("name", "Candidate")
            for item in candidates
            if any(skill in entry.casefold() for entry in item.get("skills", []))
        ]
        return f"Candidates with {skill}: {', '.join(matches)}." if matches else f"No candidates with {skill} are recorded in your workspace."

    return (
        "I can answer questions about resume totals, highest match scores, candidate skills, "
        "missing skills, score thresholds, and shortlisted counts using your workspace data."
    )
