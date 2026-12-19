from fastapi import APIRouter, Depends, HTTPException, Query

from backend.application_views import application_payload
from backend.database import get_db
from backend.models import User
from backend.schemas import CandidateStatusInput
from backend.security import get_current_user, require_role

router = APIRouter(prefix="/api/applications", tags=["Applications"])


def _visible_applications(db, current_user: User) -> list[dict]:
    if current_user.role == "candidate":
        return db.applications.list_for_candidate(current_user.id)
    return db.applications.list_for_recruiter(current_user.id)


@router.get("")
def list_applications(
    job_id: str | None = None,
    status: str | None = None,
    skill: str | None = None,
    q: str | None = None,
    min_score: float | None = Query(default=None, ge=0, le=100),
    sort: str = "score",
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    results = []
    for application in _visible_applications(db, current_user):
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
        results.sort(key=lambda item: item["submitted_at"], reverse=True)
    else:
        results.sort(key=lambda item: item["analysis"]["score"] if item["analysis"] else -1, reverse=True)
    return results


@router.get("/{application_id}")
def get_application(
    application_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = db.applications.get(application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    owner_key = "candidate_user_id" if current_user.role == "candidate" else "recruiter_id"
    if str(application.get(owner_key)) != current_user.id:
        raise HTTPException(status_code=404, detail="Application not found.")
    return application_payload(db, application)


@router.patch("/{application_id}/status")
def update_application_status(
    application_id: str,
    payload: CandidateStatusInput,
    db=Depends(get_db),
    recruiter: User = Depends(require_role("recruiter")),
):
    application = db.applications.get(application_id)
    if application is None or application.get("recruiter_id") != recruiter.id:
        raise HTTPException(status_code=404, detail="Application not found.")
    updated = db.applications.update_status(application, payload.status, recruiter.id)
    return {"application_id": updated["application_id"], "status": updated["status"]}
