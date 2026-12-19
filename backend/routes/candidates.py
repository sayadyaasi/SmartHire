from fastapi import APIRouter, Depends, HTTPException, Query

from backend.application_views import application_payload
from backend.database import get_db
from backend.models import User
from backend.schemas import CandidateStatusInput
from backend.security import require_role

router = APIRouter(prefix="/api/candidates", tags=["Candidates"])


@router.get("")
def list_candidates(
    job_id: str | None = None,
    status: str | None = None,
    skill: str | None = None,
    q: str | None = None,
    min_score: float | None = Query(default=None, ge=0, le=100),
    sort: str = "score",
    db=Depends(get_db),
    recruiter: User = Depends(require_role("recruiter")),
):
    results = []
    for application in db.applications.list_for_recruiter(recruiter.id):
        if job_id is not None and application.get("job_id") != str(job_id):
            continue
        if status and application.get("status") != status:
            continue
        if q and q.strip().casefold() not in (
            application.get("name", "") + " " + application.get("email", "")
        ).casefold():
            continue
        if skill and not any(skill.casefold() in entry.casefold() for entry in application.get("skills", [])):
            continue
        analysis = application.get("analysis") or {}
        score = float(analysis["score"]) if analysis.get("score") is not None else None
        if min_score is not None and (score is None or score < min_score):
            continue
        results.append(application_payload(db, application))

    if sort == "name":
        results.sort(key=lambda item: item["name"].casefold())
    elif sort == "newest":
        results.sort(key=lambda item: item["created_at"], reverse=True)
    else:
        results.sort(key=lambda item: item["analysis"]["score"] if item["analysis"] else -1, reverse=True)
    return results


@router.get("/{candidate_id}")
def get_candidate(
    candidate_id: str,
    db=Depends(get_db),
    recruiter: User = Depends(require_role("recruiter")),
):
    application = db.applications.get(candidate_id)
    if application is None or application.get("recruiter_id") != recruiter.id:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    return application_payload(db, application)


@router.patch("/{candidate_id}/status")
def update_candidate_status(
    candidate_id: str,
    payload: CandidateStatusInput,
    db=Depends(get_db),
    recruiter: User = Depends(require_role("recruiter")),
):
    application = db.applications.get(candidate_id)
    if application is None or application.get("recruiter_id") != recruiter.id:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    updated = db.applications.update_status(application, payload.status, recruiter.id)
    return {"id": updated["application_id"], "status": updated["status"]}
