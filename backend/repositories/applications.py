from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import (
    AnalysisResultRecord,
    CandidateRecord,
    ResumeRecord,
    UploadHistoryRecord,
    utcnow,
)
from backend.repositories.common import datetime_value, integer_id, isoformat, json_list, json_text


class ApplicationsRepository:
    def __init__(self, session: Session):
        self.session = session

    @staticmethod
    def _analysis(record: AnalysisResultRecord | None) -> dict | None:
        if record is None:
            return None
        return {
            "resume_id": str(record.resume_id),
            "job_id": str(record.job_id),
            "score": float(record.score),
            "similarity_score": float(record.similarity_score),
            "skill_coverage": float(record.skill_coverage),
            "matched_skills": json_list(record.matched_skills),
            "missing_skills": json_list(record.missing_skills),
            "category": record.category,
            "analyzed_at": isoformat(record.analyzed_at),
        }

    def _application(self, record: CandidateRecord) -> dict:
        resumes = list(self.session.scalars(
            select(ResumeRecord)
            .where(ResumeRecord.candidate_id == record.id)
            .order_by(ResumeRecord.uploaded_at.asc(), ResumeRecord.id.asc())
        ))
        analysis_record = self.session.scalar(
            select(AnalysisResultRecord)
            .where(AnalysisResultRecord.candidate_id == record.id)
            .order_by(AnalysisResultRecord.analyzed_at.desc(), AnalysisResultRecord.id.desc())
            .limit(1)
        )
        return {
            "application_id": str(record.id),
            "id": str(record.id),
            "recruiter_id": str(record.user_id),
            "candidate_user_id": str(record.candidate_user_id) if record.candidate_user_id is not None else "",
            "job_id": str(record.job_id) if record.job_id is not None else None,
            "name": record.name,
            "email": record.email or "",
            "skills": json_list(record.skills),
            "qualifications": json_list(record.qualifications),
            "experience_years": record.experience_years,
            "status": record.status,
            "created_at": isoformat(record.created_at),
            "submitted_at": isoformat(record.created_at),
            "resume_ids": [str(resume.id) for resume in resumes],
            "resume_count": len(resumes),
            "latest_resume_id": str(resumes[-1].id) if resumes else None,
            "analysis": self._analysis(analysis_record),
        }

    def get(self, application_id: str) -> dict | None:
        record_id = integer_id(application_id)
        record = self.session.get(CandidateRecord, record_id) if record_id is not None else None
        return self._application(record) if record else None

    def analyses(self, application_id: str) -> list[dict]:
        record_id = integer_id(application_id)
        if record_id is None:
            return []
        records = self.session.scalars(
            select(AnalysisResultRecord)
            .where(AnalysisResultRecord.candidate_id == record_id)
            .order_by(AnalysisResultRecord.analyzed_at.desc(), AnalysisResultRecord.id.desc())
        )
        return [self._analysis(record) for record in records]

    def list_for_recruiter(self, recruiter_id: str) -> list[dict]:
        owner_id = integer_id(recruiter_id)
        if owner_id is None:
            return []
        records = self.session.scalars(
            select(CandidateRecord)
            .where(CandidateRecord.user_id == owner_id)
            .order_by(CandidateRecord.created_at.desc(), CandidateRecord.id.desc())
        )
        return [self._application(record) for record in records]

    def list_for_candidate(self, candidate_user_id: str) -> list[dict]:
        user_id = integer_id(candidate_user_id)
        if user_id is None:
            return []
        records = self.session.scalars(
            select(CandidateRecord)
            .where(CandidateRecord.candidate_user_id == user_id)
            .order_by(CandidateRecord.created_at.desc(), CandidateRecord.id.desc())
        )
        return [self._application(record) for record in records]

    def list_upload_history(self, recruiter_id: str, limit: int = 8) -> list[dict]:
        owner_id = integer_id(recruiter_id)
        if owner_id is None:
            return []
        records = self.session.scalars(
            select(UploadHistoryRecord)
            .where(UploadHistoryRecord.user_id == owner_id)
            .order_by(UploadHistoryRecord.uploaded_at.desc(), UploadHistoryRecord.id.desc())
            .limit(limit)
        )
        result = []
        for item in records:
            candidate = self.session.get(CandidateRecord, item.candidate_id) if item.candidate_id is not None else None
            result.append({
                "filename": item.filename,
                "candidate_name": candidate.name if candidate else "Candidate",
                "candidate_user_id": str(candidate.candidate_user_id) if candidate and candidate.candidate_user_id else "",
                "status": item.status,
                "message": item.message or "",
                "uploaded_at": isoformat(item.uploaded_at),
            })
        return result

    def create_application(
        self,
        *,
        recruiter_id: str,
        candidate_user_id: str,
        job_id: str,
        name: str,
        email: str | None,
        skills: list[str],
        status: str,
        created_at: str,
    ) -> dict:
        owner_id = integer_id(recruiter_id)
        candidate_id = integer_id(candidate_user_id)
        job_record_id = integer_id(job_id)
        if owner_id is None or candidate_id is None or job_record_id is None:
            raise ValueError("Application account or job ID is invalid.")
        record = CandidateRecord(
            user_id=owner_id,
            candidate_user_id=candidate_id,
            job_id=job_record_id,
            name=name,
            email=email,
            skills=json_text(skills),
            qualifications="[]",
            experience_years=None,
            status=status,
            created_at=datetime_value(created_at) or utcnow(),
        )
        self.session.add(record)
        self.session.flush()
        return self._application(record)

    def create_analysis(self, application_id: str, resume_id: str, job_id: str, values: dict) -> dict:
        app_id = integer_id(application_id)
        resume_record_id = integer_id(resume_id)
        job_record_id = integer_id(job_id)
        if app_id is None or resume_record_id is None or job_record_id is None:
            raise ValueError("Analysis application, resume, or job ID is invalid.")
        record = AnalysisResultRecord(
            candidate_id=app_id,
            resume_id=resume_record_id,
            job_id=job_record_id,
            score=float(values["score"]),
            similarity_score=float(values["similarity_score"]),
            skill_coverage=float(values["skill_coverage"]),
            matched_skills=json_text(values.get("matched_skills", [])),
            missing_skills=json_text(values.get("missing_skills", [])),
            category=values["category"],
            analyzed_at=utcnow(),
        )
        self.session.add(record)
        self.session.flush()
        return self._analysis(record)

    def create_upload_history(
        self,
        recruiter_id: str,
        application_id: str,
        filename: str,
        status: str,
        message: str,
        uploaded_at: str,
    ) -> None:
        owner_id = integer_id(recruiter_id)
        candidate_id = integer_id(application_id)
        if owner_id is None or candidate_id is None:
            raise ValueError("Upload history account or application ID is invalid.")
        self.session.add(UploadHistoryRecord(
            user_id=owner_id,
            candidate_id=candidate_id,
            filename=filename,
            status=status,
            message=message,
            uploaded_at=datetime_value(uploaded_at) or utcnow(),
        ))
        self.session.flush()

    def update_status(self, application: dict, status: str, recruiter_id: str) -> dict | None:
        application_id = integer_id(application["application_id"])
        owner_id = integer_id(recruiter_id)
        record = self.session.get(CandidateRecord, application_id) if application_id is not None else None
        if record is None or owner_id is None or record.user_id != owner_id:
            return None
        record.status = status
        self.session.flush()
        return self._application(record)
