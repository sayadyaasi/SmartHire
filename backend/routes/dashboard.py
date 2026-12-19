from fastapi import APIRouter, Depends

from backend.database import get_db
from backend.models import User
from backend.security import require_role

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("")
def recruiter_dashboard(
    db=Depends(get_db),
    recruiter: User = Depends(require_role("recruiter")),
):
    jobs = db.jobs.list_for_recruiter(recruiter.id)
    applications = db.applications.list_for_recruiter(recruiter.id)
    statuses = {
        state: sum(1 for item in applications if item.get("status") == state)
        for state in ("shortlisted", "rejected", "review", "hired")
    }

    scores = []
    for application in applications:
        for analysis in db.applications.analyses(application["application_id"]):
            scores.append(float(analysis["score"]))
    score_bands = {"0–44": 0, "45–74": 0, "75–100": 0}
    for score in scores:
        if score < 45:
            score_bands["0–44"] += 1
        elif score < 75:
            score_bands["45–74"] += 1
        else:
            score_bands["75–100"] += 1

    recent = db.applications.list_upload_history(recruiter.id)
    return {
        "total_resumes": sum(int(item.get("resume_count", 0)) for item in applications),
        "total_candidates": len(applications),
        "total_jobs": len(jobs),
        "open_jobs": sum(1 for job in jobs if job.get("is_open")),
        "shortlisted_candidates": statuses["shortlisted"],
        "rejected_candidates": statuses["rejected"],
        "review_candidates": statuses["review"],
        "hired_candidates": statuses["hired"],
        "average_match_score": round(sum(scores) / len(scores), 1) if scores else 0.0,
        "status_chart": [{"name": key.title(), "value": value} for key, value in statuses.items()],
        "score_chart": [{"name": key, "value": value} for key, value in score_bands.items()],
        "recent_uploads": [{
            "filename": item.get("filename", ""),
            "candidate_name": item.get("candidate_name") or "Candidate",
            "status": item.get("status", "processed"),
            "uploaded_at": item.get("uploaded_at", ""),
        } for item in recent],
    }
