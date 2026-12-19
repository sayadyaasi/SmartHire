def application_payload(db, application: dict) -> dict:
    job = db.jobs.get(application.get("job_id", "")) if application.get("job_id") else None
    resumes = []
    for resume_id in application.get("resume_ids", []):
        resume = db.resumes.get(str(resume_id))
        if resume:
            resumes.append(resume)
    resumes.sort(key=lambda item: item.get("uploaded_at", ""), reverse=True)

    analysis = application.get("analysis") or None
    latest_resume = next(
        (resume for resume in resumes if str(resume["resume_id"]) == str(application.get("latest_resume_id"))),
        resumes[0] if resumes else None,
    )
    public_resumes = [{
        "id": item["resume_id"],
        "filename": item["filename"],
        "uploaded_at": item.get("uploaded_at", ""),
    } for item in resumes]
    return {
        "id": application["application_id"],
        "application_id": application["application_id"],
        "candidate_user_id": application["candidate_user_id"],
        "name": application.get("name", ""),
        "email": application.get("email", ""),
        "skills": application.get("skills", []),
        "status": application.get("status", "review"),
        "created_at": application.get("created_at", ""),
        "submitted_at": application.get("submitted_at", application.get("created_at", "")),
        "job_id": application.get("job_id") or None,
        "job_title": job["title"] if job else "Job no longer available",
        "resume_id": latest_resume.get("resume_id") if latest_resume else None,
        "resume_filename": latest_resume.get("filename") if latest_resume else None,
        "resumes": public_resumes,
        "processing_status": "processed" if analysis else "pending",
        "analysis": {
            "score": float(analysis["score"]),
            "similarity_score": float(analysis["similarity_score"]),
            "skill_coverage": float(analysis["skill_coverage"]),
            "matched_skills": analysis.get("matched_skills", []),
            "missing_skills": analysis.get("missing_skills", []),
            "category": analysis.get("category", "review"),
        } if analysis else None,
    }
