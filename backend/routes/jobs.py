from fastapi import APIRouter, Depends, HTTPException

from backend.database import get_db
from backend.models import User
from backend.ranking import normalize_required_skills
from backend.schemas import JobInput, JobStatusInput
from backend.security import get_current_user, require_role

router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


def job_dict(job: dict) -> dict:
    return {
        "id": job["job_id"],
        "title": job["title"],
        "description": job["description"],
        "required_skills": job.get("required_skills", []),
        "qualifications": job.get("qualifications", ""),
        "experience": job.get("experience", ""),
        "is_open": job.get("is_open", False),
        "created_at": job.get("created_at", ""),
    }


def _job_values(payload: JobInput) -> dict:
    return {
        "title": payload.title.strip(),
        "description": payload.description.strip(),
        "required_skills": normalize_required_skills(payload.required_skills),
        "qualifications": payload.qualifications.strip(),
        "experience": payload.experience.strip(),
    }


@router.get("")
def list_jobs(
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    jobs = db.jobs.list_open() if current_user.role == "candidate" else db.jobs.list_for_recruiter(current_user.id)
    return [job_dict(job) for job in jobs]


@router.get("/{job_id}")
def get_job(
    job_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.jobs.get(job_id)
    if job is None or (current_user.role == "candidate" and not job.get("is_open")):
        raise HTTPException(status_code=404, detail="Job opening not found.")
    if current_user.role not in {"candidate", "recruiter"}:
        raise HTTPException(status_code=403, detail="This action is not available for your account role.")
    if current_user.role == "recruiter" and job["recruiter_id"] != current_user.id:
        raise HTTPException(status_code=404, detail="Job opening not found.")
    return job_dict(job)


@router.post("", status_code=201)
def create_job(
    payload: JobInput,
    db=Depends(get_db),
    recruiter: User = Depends(require_role("recruiter")),
):
    return job_dict(db.jobs.create(recruiter.id, _job_values(payload)))


def owned_job(db, recruiter_id: str, job_id: str) -> dict:
    job = db.jobs.get(job_id)
    if job is None or job["recruiter_id"] != str(recruiter_id):
        raise HTTPException(status_code=404, detail="Job opening not found.")
    return job


@router.put("/{job_id}")
def update_job(
    job_id: str,
    payload: JobInput,
    db=Depends(get_db),
    recruiter: User = Depends(require_role("recruiter")),
):
    job = owned_job(db, recruiter.id, job_id)
    return job_dict(db.jobs.update(job, _job_values(payload)))


@router.patch("/{job_id}/status")
def update_job_status(
    job_id: str,
    payload: JobStatusInput,
    db=Depends(get_db),
    recruiter: User = Depends(require_role("recruiter")),
):
    job = owned_job(db, recruiter.id, job_id)
    return job_dict(db.jobs.set_open(job, payload.is_open))
