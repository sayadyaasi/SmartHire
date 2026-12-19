import json
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from backend.config import PROJECT_ROOT, UPLOAD_DIR
from backend.repositories.applications import make_application


_UNLINKED_CANDIDATE_PREFIX = "LEGACY-UNLINKED#"
_UNASSIGNED_RECRUITER = "LEGACY-UNASSIGNED"


def _json_list(value, field: str) -> list:
    if not value:
        return []
    try:
        result = json.loads(value)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot migrate malformed JSON in {field}.") from exc
    if not isinstance(result, list):
        raise ValueError(f"Cannot migrate {field}: expected a JSON list.")
    return result


def _iso(value) -> str:
    if not value:
        return datetime.now(timezone.utc).isoformat()
    if isinstance(value, datetime):
        parsed = value
    else:
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return str(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.isoformat()


def _rows(connection: sqlite3.Connection, table: str) -> list[dict]:
    existing = {
        row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    if table not in existing:
        return []
    return [dict(row) for row in connection.execute(f'SELECT * FROM "{table}"')]


def _file_reference(value: str) -> str:
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = PROJECT_ROOT / candidate
    resolved = candidate.resolve()
    try:
        relative_to_uploads = resolved.relative_to(UPLOAD_DIR.resolve())
    except ValueError as exc:
        raise ValueError(
            "A legacy resume path is outside the project's uploads folder; "
            "no data was exported. Back up that file and move/copy it into uploads before retrying."
        ) from exc
    if not resolved.is_file():
        raise ValueError(
            "A legacy resume file is missing; no data was exported. Restore it from backup before retrying."
        )
    return (Path("uploads") / relative_to_uploads).as_posix()


def _preflight(
    users: list[dict],
    jobs: list[dict],
    candidates: list[dict],
    resumes: list[dict],
    analyses: list[dict],
    history: list[dict],
) -> None:
    normalized_emails = set()
    for user in users:
        email = str(user.get("email", "")).strip().lower()
        if not email:
            raise ValueError("A legacy account has no email address; export stopped before writing.")
        if email in normalized_emails:
            raise ValueError("Legacy accounts contain duplicate case-insensitive email addresses; export stopped before writing.")
        normalized_emails.add(email)

    user_ids = {str(user["id"]) for user in users}
    job_ids = {str(job["id"]) for job in jobs}
    for job in jobs:
        if str(job.get("user_id")) not in user_ids:
            raise ValueError("A legacy job has no matching recruiter account; export stopped before writing.")
    candidate_ids = {str(candidate["id"]) for candidate in candidates}
    resume_ids = {str(resume["id"]) for resume in resumes}
    for candidate in candidates:
        if str(candidate.get("user_id")) not in user_ids:
            raise ValueError("A legacy application has no matching recruiter account; export stopped before writing.")
        if candidate.get("job_id") is not None and str(candidate["job_id"]) not in job_ids:
            raise ValueError("A legacy application has a missing job; export stopped before writing.")
    for resume in resumes:
        if str(resume.get("candidate_id")) not in candidate_ids:
            raise ValueError("A legacy resume has no matching application record; export stopped before writing.")
        _file_reference(str(resume.get("file_path", "")))
    for analysis in analyses:
        if str(analysis.get("candidate_id")) not in candidate_ids or str(analysis.get("resume_id")) not in resume_ids:
            raise ValueError("A legacy analysis has a missing application or resume; export stopped before writing.")
        if analysis.get("job_id") is not None and str(analysis["job_id"]) not in {str(job["id"]) for job in jobs}:
            raise ValueError("A legacy analysis has a missing job; export stopped before writing.")
    for activity in history:
        if str(activity.get("user_id")) not in user_ids:
            raise ValueError("A legacy upload-history item has no matching recruiter account; export stopped before writing.")


def _scan_items(table) -> list[dict]:
    request = {"ConsistentRead": True}
    items = []
    while True:
        response = table.scan(**request)
        items.extend(response.get("Items", []))
        next_key = response.get("LastEvaluatedKey")
        if not next_key:
            return items
        request["ExclusiveStartKey"] = next_key


def export_sqlite_to_dynamodb(source_path: str | Path, db) -> dict[str, dict[str, int]]:
    """Idempotently copy SQLite records; this never modifies or deletes the source."""
    path = Path(source_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"SQLite source database does not exist: {path}")
    source = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    source.row_factory = sqlite3.Row
    try:
        users = _rows(source, "users")
        jobs = _rows(source, "job_descriptions")
        candidates = _rows(source, "candidates")
        resumes = _rows(source, "resumes")
        analyses = _rows(source, "analysis_results")
        history = _rows(source, "upload_history")
        _preflight(users, jobs, candidates, resumes, analyses, history)

        user_items = []
        for row in users:
            email = str(row["email"]).strip().lower()
            item = {
                "email": email,
                "SK": "PROFILE",
                "user_id": str(row["id"]),
                "name": row["name"],
                "password_hash": row["password_hash"],
                "role": row.get("role") or "recruiter",
                "auth_version": int(row.get("auth_version") or 0),
                "created_at": _iso(row.get("created_at")),
            }
            user_items.append(item)
        job_items = []
        for row in jobs:
            job_id = str(row["id"])
            created_at = _iso(row.get("created_at"))
            item = {
                "job_id": job_id,
                "SK": "JOB",
                "recruiter_id": str(row["user_id"]),
                "title": row["title"],
                "description": row["description"],
                "required_skills": _json_list(row.get("required_skills"), "job required_skills"),
                "qualifications": row.get("qualifications") or "",
                "experience": row.get("experience") or "",
                "is_open": bool(row.get("is_open", True)),
                "created_at": created_at,
                "created_at_job_id": f"{created_at}#{job_id}",
            }
            if item["is_open"]:
                item["open_bucket"] = "OPEN"
            job_items.append(item)

        candidate_by_id = {str(item["id"]): item for item in candidates}
        resumes_by_application = defaultdict(list)
        resume_items = []
        for row in resumes:
            resume_id = str(row["id"])
            application_id = str(row["candidate_id"])
            candidate = candidate_by_id[application_id]
            uploaded_at = _iso(row.get("uploaded_at"))
            user_id = candidate.get("candidate_user_id")
            candidate_user_id = (
                str(user_id) if user_id is not None and str(user_id)
                else f"{_UNLINKED_CANDIDATE_PREFIX}{application_id}"
            )
            item = {
                "resume_id": resume_id,
                "SK": "RESUME",
                "application_id": application_id,
                "candidate_user_id": candidate_user_id,
                "uploaded_at": uploaded_at,
                "uploaded_at_resume_id": f"{uploaded_at}#{resume_id}",
                "filename": row["filename"],
                "file_path": _file_reference(str(row["file_path"])),
            }
            resume_items.append(item)
            resumes_by_application[application_id].append(item)

        analyses_by_application = defaultdict(list)
        analysis_items_by_application = defaultdict(list)
        candidate_ids = {str(item["id"]) for item in candidates}
        for row in analyses:
            application_id = str(row["candidate_id"])
            if application_id not in candidate_ids:
                raise ValueError("A legacy analysis has no matching application record; export stopped before writing.")
            analyzed_at = _iso(row.get("analyzed_at"))
            analysis = {
                "resume_id": str(row["resume_id"]),
                "job_id": str(row["job_id"]),
                "score": float(row["score"]),
                "similarity_score": float(row["similarity_score"]),
                "skill_coverage": float(row["skill_coverage"]),
                "matched_skills": _json_list(row.get("matched_skills"), "analysis matched_skills"),
                "missing_skills": _json_list(row.get("missing_skills"), "analysis missing_skills"),
                "category": row["category"],
                "analyzed_at": analyzed_at,
            }
            analyses_by_application[application_id].append(analysis)
            analysis_items_by_application[application_id].append({
                "application_id": application_id,
                "SK": f"ANALYSIS#{analysis['resume_id']}#{analyzed_at}",
                **analysis,
            })

        application_rows = []
        for row in candidates:
            application_id = str(row["id"])
            job_id = str(row["job_id"]) if row.get("job_id") is not None else None
            recruiter_id = str(row.get("user_id") or _UNASSIGNED_RECRUITER)
            account_id = row.get("candidate_user_id")
            candidate_user_id = (
                str(account_id) if account_id is not None and str(account_id)
                else f"{_UNLINKED_CANDIDATE_PREFIX}{application_id}"
            )
            attached_resumes = sorted(
                resumes_by_application[application_id],
                key=lambda item: item["uploaded_at"],
            )
            attached_analyses = analyses_by_application[application_id]
            latest_resume = attached_resumes[-1] if attached_resumes else None
            latest_analysis = None
            if latest_resume:
                matching = [
                    item for item in attached_analyses
                    if item["resume_id"] == latest_resume["resume_id"]
                    and (job_id is None or item["job_id"] == job_id)
                ]
                if matching:
                    latest_analysis = max(matching, key=lambda item: item["analyzed_at"])
            created_at = _iso(row.get("created_at"))
            application = make_application(
                application_id=application_id,
                recruiter_id=recruiter_id,
                candidate_user_id=candidate_user_id,
                job_id=job_id,
                name=row["name"],
                email=row.get("email"),
                skills=_json_list(row.get("skills"), "candidate skills"),
                status=row.get("status") or "review",
                created_at=created_at,
                resume_ids=[item["resume_id"] for item in attached_resumes],
                analysis=latest_analysis,
            )
            application["qualifications"] = _json_list(row.get("qualifications"), "candidate qualifications")
            application["experience_years"] = row.get("experience_years")
            application["user_id"] = recruiter_id
            application["candidate_user_id"] = candidate_user_id
            if job_id is not None:
                application["job_id"] = job_id
            else:
                application.pop("job_id", None)
            application["score_sort_key"] = (
                f"{float(latest_analysis['score']):06.2f}#{created_at}#{application_id}"
                if latest_analysis else f"-01.00#{created_at}#{application_id}"
            )
            application_rows.append((application, analysis_items_by_application[application_id]))

        activities = []
        for row in history:
            recruiter_id = str(row["user_id"])
            uploaded_at = _iso(row.get("uploaded_at"))
            candidate_id = str(row["candidate_id"]) if row.get("candidate_id") is not None else ""
            candidate_row = next(
                (item for item in candidates if str(item["id"]) == candidate_id),
                None,
            )
            activities.append({
                "application_id": f"RECRUITER#{recruiter_id}",
                "SK": f"ACTIVITY#{uploaded_at}#LEGACY#{row['id']}",
                "filename": row["filename"],
                "candidate_name": candidate_row.get("name") if candidate_row else "Candidate",
                "candidate_user_id": str(candidate_row.get("candidate_user_id") or "") if candidate_row else "",
                "status": row["status"],
                "message": row.get("message") or "",
                "uploaded_at": uploaded_at,
            })

        for item in user_items:
            db.users.table.put_item(Item=item)
        for item in job_items:
            db.jobs.table.put_item(Item=item)
        for item in resume_items:
            db.resumes.table.put_item(Item=item)
            matching_resume = next(row for row in resumes if str(row["id"]) == item["resume_id"])
            text = matching_resume.get("extracted_text") or ""
            for offset in range(0, len(text), 70000):
                db.resumes.table.put_item(Item={
                    "resume_id": item["resume_id"],
                    "SK": f"TEXT#{offset // 70000:06d}",
                    "text": text[offset:offset + 70000],
                })
        for application, application_analyses in application_rows:
            db.applications.import_application(application, application_analyses)
        for activity in activities:
            db.applications.import_activity(activity)

        users_target = [item for item in _scan_items(db.users.table) if item.get("SK") == "PROFILE"]
        jobs_target = [item for item in _scan_items(db.jobs.table) if item.get("SK") == "JOB"]
        resume_target = [item for item in _scan_items(db.resumes.table) if item.get("SK") == "RESUME"]
        app_items = _scan_items(db.applications.table)
        app_target = [item for item in app_items if item.get("SK") == "APPLICATION"]
        analysis_target = [item for item in app_items if str(item.get("SK", "")).startswith("ANALYSIS#")]
        activity_target = [item for item in app_items if str(item.get("SK", "")).startswith("ACTIVITY#")]
        counts = {
            "users": {"sqlite": len(users), "dynamodb": len(users_target)},
            "jobs": {"sqlite": len(jobs), "dynamodb": len(jobs_target)},
            "applications": {"sqlite": len(candidates), "dynamodb": len(app_target)},
            "resumes": {"sqlite": len(resumes), "dynamodb": len(resume_target)},
            "analyses": {"sqlite": len(analyses), "dynamodb": len(analysis_target)},
            "upload_history": {"sqlite": len(history), "dynamodb": len(activity_target)},
        }
        mismatches = [name for name, count in counts.items() if count["sqlite"] != count["dynamodb"]]
        if mismatches:
            raise RuntimeError(f"Export verification count mismatch for: {', '.join(mismatches)}")
        return counts
    finally:
        source.close()
