import uuid
from datetime import datetime, timezone
from pathlib import Path

from botocore.exceptions import ClientError
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from backend.application_views import application_payload
from backend.config import MAX_UPLOAD_BYTES, PROJECT_ROOT, UPLOAD_DIR
from backend.database import get_db
from backend.models import User
from backend.ranking import rank_resume
from backend.repositories.applications import make_analysis, make_application
from backend.resume_parser import extract_email, extract_name, extract_pdf_text, extract_skills
from backend.security import require_role

router = APIRouter(prefix="/api/resumes", tags=["Resumes"])


async def read_pdf(upload: UploadFile) -> tuple[bytes, str, str]:
    filename = Path(upload.filename or "resume.pdf").name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail=f"{filename}: only PDF uploads are supported.")
    content = await upload.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"{filename}: file exceeds the configured size limit.")
    try:
        text = extract_pdf_text(content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"{filename}: {exc}") from exc
    return content, text, filename


def _delete_resume_and_file(db, resume_id: str, stored_path: Path) -> None:
    db.resumes.delete(resume_id)
    stored_path.unlink(missing_ok=True)


def persist_application(
    db,
    job: dict,
    candidate_user: User,
    filename: str,
    content: bytes,
    extracted_text: str,
) -> dict:
    skills = extract_skills(extracted_text)
    analysis_data = rank_resume(extracted_text, job["description"], job.get("required_skills", []))
    applicant_name = extract_name(extracted_text) or candidate_user.name
    applicant_email = extract_email(extracted_text) or candidate_user.email
    application_id = uuid.uuid4().hex
    resume_id = uuid.uuid4().hex
    uploaded_at = datetime.now(timezone.utc).isoformat()
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored_path = UPLOAD_DIR / f"{resume_id}.pdf"
    stored_path.write_bytes(content)
    metadata = {
        "resume_id": resume_id,
        "application_id": application_id,
        "candidate_user_id": candidate_user.id,
        "uploaded_at": uploaded_at,
        "uploaded_at_resume_id": f"{uploaded_at}#{resume_id}",
        "filename": filename,
        "file_path": stored_path.relative_to(PROJECT_ROOT).as_posix(),
    }
    analysis = make_analysis(resume_id, job["job_id"], analysis_data)
    analysis.update({
        "candidate_name": applicant_name,
        "candidate_email": applicant_email,
    })
    application = make_application(
        application_id=application_id,
        recruiter_id=job["recruiter_id"],
        candidate_user_id=candidate_user.id,
        job_id=job["job_id"],
        name=applicant_name,
        email=applicant_email,
        skills=skills,
        status="review",
        created_at=uploaded_at,
        resume_ids=[resume_id],
        analysis=analysis,
    )
    application["score_sort_key"] = f"{analysis['score']:06.2f}#{uploaded_at}#{application_id}"
    activity = {
        "filename": filename,
        "candidate_name": applicant_name,
        "candidate_user_id": candidate_user.id,
        "status": "processed",
        "message": f"Resume analyzed for {job['title']}.",
        "uploaded_at": uploaded_at,
    }

    try:
        db.resumes.create(metadata, extracted_text)
        db.applications.create_application(application, analysis, activity)
    except ClientError as exc:
        _delete_resume_and_file(db, resume_id, stored_path)
        if exc.response.get("Error", {}).get("Code") == "TransactionCanceledException":
            raise HTTPException(
                status_code=409,
                detail="You have already applied for this opening. View your application to track its status.",
            ) from exc
        raise
    except Exception:
        _delete_resume_and_file(db, resume_id, stored_path)
        raise

    return {
        "status": "success",
        "candidate_id": application_id,
        "candidate_name": applicant_name,
        "email": applicant_email,
        "resume_id": resume_id,
        "job_id": job["job_id"],
        "job_title": job["title"],
        **analysis_data,
    }


@router.post("/my-upload")
async def candidate_upload(
    job_id: str,
    file: UploadFile = File(...),
    db=Depends(get_db),
    candidate_user: User = Depends(require_role("candidate")),
):
    job = db.jobs.get(job_id)
    if job is None or not job.get("is_open"):
        raise HTTPException(status_code=404, detail="This job opening is not available.")
    content, text, filename = await read_pdf(file)
    return persist_application(db, job, candidate_user, filename, content, text)


@router.get("/my-files")
def my_resume_files(
    db=Depends(get_db),
    candidate_user: User = Depends(require_role("candidate")),
):
    result = []
    for resume in db.resumes.list_for_candidate(candidate_user.id):
        application = db.applications.get(resume["application_id"])
        if application is None or application.get("candidate_user_id") != candidate_user.id:
            continue
        job = db.jobs.get(application.get("job_id", ""))
        result.append({
            "resume_id": resume["resume_id"],
            "filename": resume["filename"],
            "uploaded_at": resume.get("uploaded_at", ""),
            "application_id": application["application_id"],
            "job_id": application.get("job_id"),
            "job_title": job["title"] if job else "Job no longer available",
            "analysis": {
                "score": float(application["analysis"]["score"]),
                "matched_skills": application["analysis"].get("matched_skills", []),
                "missing_skills": application["analysis"].get("missing_skills", []),
            } if application.get("analysis") else None,
        })
    return result


@router.get("/mine")
def my_resumes(
    db=Depends(get_db),
    candidate_user: User = Depends(require_role("candidate")),
):
    result = []
    for application in db.applications.list_for_candidate(candidate_user.id):
        item = application_payload(db, application)
        result.append({
            "candidate_id": application["application_id"],
            "job_id": application.get("job_id"),
            "job_title": item["job_title"],
            "status": application.get("status", "review"),
            "submitted_at": application.get("submitted_at", ""),
            "resume_id": item["resume_id"],
            "resume_filename": item["resume_filename"],
            "processing_status": item["processing_status"],
            "analysis": item["analysis"],
        })
    return result


@router.get("/history")
def my_application_history(
    db=Depends(get_db),
    candidate_user: User = Depends(require_role("candidate")),
):
    return my_resumes(db, candidate_user)


@router.get("/{resume_id}/download")
def download_resume(
    resume_id: str,
    db=Depends(get_db),
    current_user: User = Depends(require_role("recruiter", "candidate")),
):
    resume = db.resumes.get(resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found.")
    application = db.applications.get(resume["application_id"])
    if application is None:
        raise HTTPException(status_code=404, detail="Resume not found.")
    allowed = (
        application.get("candidate_user_id") == current_user.id
        if current_user.role == "candidate"
        else application.get("recruiter_id") == current_user.id
    )
    if not allowed:
        raise HTTPException(status_code=404, detail="Resume not found.")

    relative_path = Path(resume["file_path"])
    if relative_path.is_absolute():
        raise HTTPException(status_code=404, detail="Resume file not found.")
    upload_root = UPLOAD_DIR.resolve()
    file_path = (PROJECT_ROOT / relative_path).resolve()
    try:
        file_path.relative_to(upload_root)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Resume file not found.") from exc
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Resume file not found.")
    return FileResponse(file_path, media_type="application/pdf", filename=resume["filename"])
