import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from backend.database import create_database_engine, get_db, initialize_database
from backend.main import app
from backend.models import CandidateRecord, UserRecord
from backend.ranking import normalize_required_skills, rank_resume
from backend.repositories.core import SQLiteRepositories
from backend.security import hash_password, verify_password


def create_text_pdf(name: str, email: str, body: str) -> bytes:
    content = f"BT /F1 12 Tf 72 720 Td ({name}) Tj 0 -18 Td ({email}) Tj 0 -18 Td ({body}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R /Count 1 >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF".encode())
    return bytes(pdf)


class ResumeAIAPITests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(prefix="resumeai-sqlite-test-")
        self.project_path = Path(self.temp_dir.name)
        self.upload_path = self.project_path / "uploads"
        self.upload_path.mkdir()
        self.engine = create_database_engine(self.project_path / "test.db")
        initialize_database(self.engine)
        self.test_sessions = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)

        def override_get_db():
            session = self.test_sessions()
            try:
                yield SQLiteRepositories(session)
                session.commit()
            except Exception:
                session.rollback()
                raise
            finally:
                session.close()

        self.override_get_db = override_get_db
        app.dependency_overrides[get_db] = override_get_db
        self.startup_patch = patch("backend.main.initialize_database", return_value=None)
        self.startup_patch.start()
        self.patches = [
            patch("backend.config.UPLOAD_DIR", self.upload_path),
            patch("backend.routes.resumes.UPLOAD_DIR", self.upload_path),
            patch("backend.config.PROJECT_ROOT", self.project_path),
            patch("backend.routes.resumes.PROJECT_ROOT", self.project_path),
        ]
        for item in self.patches:
            item.start()
        self.client = TestClient(app, raise_server_exceptions=False)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        app.dependency_overrides.pop(get_db, None)
        self.startup_patch.stop()
        for item in reversed(self.patches):
            item.stop()
        self.engine.dispose()
        self.temp_dir.cleanup()

    def register(self, role="recruiter", email="recruiter@example.com", name="Taylor Recruiter"):
        response = self.client.post("/api/auth/register", json={
            "name": name,
            "email": email,
            "password": "test-password-123",
            "role": role,
        })
        self.assertEqual(response.status_code, 201, response.text)
        data = response.json()
        self.client.headers.update({"Authorization": f"Bearer {data['access_token']}"})
        return data

    def create_job(self):
        response = self.client.post("/api/jobs", json={
            "title": "Python Engineer",
            "description": "Build reliable Python APIs and data services with SQL and AWS.",
            "required_skills": ["Python", "SQL", "AWS"],
            "experience": "3+ years",
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_requirement_normalization_handles_bullets_separate_skills_and_aliases(self):
        bullet_requirements = [
            "Required skills:\n\u2022 Python\n\u2022 SQL\n- FastAPI - REST APIs - HTML and CSS - JavaScript - Git and GitHub"
        ]
        expected = [
            "Python", "SQL", "FastAPI", "REST API", "HTML", "CSS",
            "JavaScript", "Git", "GitHub",
        ]
        self.assertEqual(normalize_required_skills(bullet_requirements), expected)
        self.assertEqual(
            normalize_required_skills([
                "Python", "SQL", "FastAPI", "REST APIs", "HTML/CSS",
                "HTML and CSS", "JavaScript", "Git", "GitHub",
            ]),
            expected,
        )

        result = rank_resume(
            "Python SQL FastAPI REST APIs HTML/CSS JavaScript Git GitHub",
            "Python SQL FastAPI REST APIs HTML and CSS JavaScript Git and GitHub",
            bullet_requirements,
        )
        self.assertEqual(result["matched_skills"], expected)
        self.assertEqual(result["missing_skills"], [])
        self.assertEqual(result["skill_coverage"], 100.0)

    def test_job_create_and_update_normalize_pasted_bullet_requirements(self):
        self.register()
        payload = {
            "title": "Python Engineer",
            "description": "Build reliable services using Python and modern web technologies.",
            "required_skills": [
                "- Python - SQL - FastAPI - REST APIs - HTML/CSS - JavaScript - Git and GitHub"
            ],
        }
        created = self.client.post("/api/jobs", json=payload)
        self.assertEqual(created.status_code, 201, created.text)
        expected = [
            "Python", "SQL", "FastAPI", "REST API", "HTML", "CSS",
            "JavaScript", "Git", "GitHub",
        ]
        self.assertEqual(created.json()["required_skills"], expected)

        payload["required_skills"] = [
            "Python", "SQL", "FastAPI", "REST APIs", "HTML and CSS",
            "JavaScript", "Git and GitHub",
        ]
        updated = self.client.put(f"/api/jobs/{created.json()['id']}", json=payload)
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["required_skills"], expected)

    def test_auth_roles_logout_and_authorization(self):
        candidate = self.register(role="candidate", email="person@example.com", name="Jordan Person")
        self.assertEqual(candidate["user"]["role"], "candidate")
        with self.test_sessions() as session:
            user = session.scalar(select(UserRecord).where(UserRecord.email == "person@example.com"))
            self.assertTrue(verify_password("test-password-123", user.password_hash))
            self.assertNotEqual(user.password_hash, "test-password-123")

        self.assertEqual(self.client.get("/api/dashboard").status_code, 403)
        self.assertEqual(self.client.post("/api/jobs", json={
            "title": "Not allowed",
            "description": "Candidates may not create job descriptions.",
        }).status_code, 403)
        self.assertEqual(self.client.get("/api/candidates").status_code, 403)
        self.assertEqual(self.client.post("/api/chat", json={"question": "How many resumes?"}).status_code, 403)

        login = self.client.post("/api/auth/login", json={
            "email": "person@example.com",
            "password": "test-password-123",
        })
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.json()["user"]["role"], "candidate")
        self.client.headers.update({"Authorization": f"Bearer {login.json()['access_token']}"})
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 200)
        self.assertEqual(self.client.get("/api/jobs").status_code, 401)

    def test_candidate_to_recruiter_application_workflow(self):
        recruiter = self.register()
        job = self.create_job()
        self.assertEqual(job["required_skills"], ["Python", "SQL", "AWS"])
        recruiter_login = self.client.post("/api/auth/login", json={
            "email": "recruiter@example.com",
            "password": "test-password-123",
        })
        self.assertEqual(recruiter_login.status_code, 200)

        candidate = self.register(role="candidate", email="jordan@example.com", name="Jordan Applicant")
        self.assertEqual(candidate["user"]["role"], "candidate")
        candidate_login = self.client.post("/api/auth/login", json={
            "email": "jordan@example.com",
            "password": "test-password-123",
        })
        self.assertEqual(candidate_login.status_code, 200)
        candidate_token = candidate_login.json()["access_token"]
        self.client.headers.update({"Authorization": f"Bearer {candidate_token}"})
        self.assertEqual(self.client.get("/api/jobs").json()[0]["id"], job["id"])
        self.assertEqual(self.client.get(f"/api/jobs/{job['id']}").json()["required_skills"], ["Python", "SQL", "AWS"])

        pdf = create_text_pdf(
            "Jordan Applicant",
            "jordan@example.com",
            "Python SQL AWS data engineer builds reliable APIs and data pipelines.",
        )
        response = self.client.post(
            f"/api/resumes/my-upload?job_id={job['id']}",
            files={"file": ("jordan.pdf", pdf, "application/pdf")},
        )
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result["candidate_name"], "Jordan Applicant")
        self.assertEqual(result["email"], "jordan@example.com")
        self.assertEqual(result["matched_skills"], ["Python", "SQL", "AWS"])
        self.assertEqual(result["missing_skills"], [])
        self.assertGreater(result["score"], 0)
        self.assertEqual(result["job_id"], job["id"])
        application_id = result["candidate_id"]
        resume_id = result["resume_id"]
        my_application = self.client.get("/api/applications").json()[0]
        self.assertEqual(my_application["application_id"], application_id)
        self.assertEqual(my_application["resume_id"], resume_id)
        self.assertEqual(self.client.get(f"/api/applications/{application_id}").status_code, 200)
        self.assertEqual(len(self.client.get("/api/resumes/my-files").json()), 1)

        duplicate = self.client.post(
            f"/api/resumes/my-upload?job_id={job['id']}",
            files={"file": ("again.pdf", pdf, "application/pdf")},
        )
        self.assertEqual(duplicate.status_code, 409)

        recruiter_token = recruiter_login.json()["access_token"]
        self.client.headers.update({"Authorization": f"Bearer {recruiter_token}"})
        self.assertEqual(self.client.get("/api/resumes/my-files").status_code, 403)
        applications = self.client.get(
            "/api/applications",
            params={"job_id": job["id"], "skill": "python", "min_score": 1},
        )
        self.assertEqual(applications.status_code, 200)
        self.assertEqual(applications.json()[0]["name"], "Jordan Applicant")
        self.assertEqual(
            self.client.get("/api/applications", params={"status": "review", "sort": "newest"}).json()[0]["application_id"],
            application_id,
        )
        status_response = self.client.patch(
            f"/api/applications/{application_id}/status",
            json={"status": "shortlisted"},
        )
        self.assertEqual(status_response.json()["status"], "shortlisted")
        dashboard = self.client.get("/api/dashboard").json()
        self.assertEqual(dashboard["total_candidates"], 1)
        self.assertEqual(dashboard["total_resumes"], 1)
        self.assertEqual(dashboard["shortlisted_candidates"], 1)
        self.assertEqual(dashboard["total_jobs"], 1)
        self.assertGreater(dashboard["average_match_score"], 0)
        self.assertEqual(len(dashboard["recent_uploads"]), 1)
        chat = self.client.post("/api/chat", json={"question": "How many resumes have been uploaded?"}).json()
        self.assertIn("1 uploaded resume", chat["answer"])
        self.assertIn(
            "Jordan Applicant",
            self.client.post("/api/chat", json={"question": "Which candidates have Python skills?"}).json()["answer"],
        )
        self.assertIn(
            "Jordan Applicant",
            self.client.post("/api/chat", json={"question": "Show candidates with scores above 0%."}).json()["answer"],
        )
        self.assertIn(
            "1 candidate is shortlisted",
            self.client.post("/api/chat", json={"question": "How many candidates have been shortlisted?"}).json()["answer"],
        )
        download = self.client.get(f"/api/resumes/{resume_id}/download")
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download.content, pdf)
        self.assertEqual(recruiter["user"]["role"], "recruiter")

        self.client.headers.pop("Authorization")
        second_recruiter = self.register(
            role="recruiter",
            email="another-recruiter@example.com",
            name="Another Recruiter",
        )
        self.assertEqual(second_recruiter["user"]["role"], "recruiter")
        self.assertEqual(self.client.get("/api/applications").json(), [])
        self.assertEqual(self.client.get("/api/jobs").json(), [])

        self.client.headers.update({"Authorization": f"Bearer {candidate_token}"})
        self.assertEqual(self.client.get(f"/api/applications/{application_id}").json()["status"], "shortlisted")
        self.assertEqual(self.client.get("/api/dashboard").status_code, 403)

    def test_candidate_cannot_read_or_download_another_candidates_application(self):
        recruiter = self.register()
        job = self.create_job()
        self.client.headers.pop("Authorization")
        candidate = self.register(role="candidate", email="applicant@example.com", name="Alex Applicant")
        pdf = create_text_pdf("Alex Applicant", "alex@example.com", "Python SQL AWS API engineer")
        submitted = self.client.post(
            f"/api/resumes/my-upload?job_id={job['id']}",
            files={"file": ("alex.pdf", pdf, "application/pdf")},
        )
        self.assertEqual(submitted.status_code, 200, submitted.text)
        self.assertEqual(len(self.client.get("/api/resumes/mine").json()), 1)
        self.assertEqual(self.client.get(f"/api/resumes/{submitted.json()['resume_id']}/download").status_code, 200)

        other = self.register(role="candidate", email="other@example.com", name="Other User")
        self.assertNotEqual(candidate["user"]["id"], other["user"]["id"])
        self.assertEqual(self.client.get("/api/resumes/mine").json(), [])
        self.assertEqual(self.client.get("/api/applications").json(), [])
        self.assertEqual(self.client.get(f"/api/applications/{submitted.json()['candidate_id']}").status_code, 404)
        self.assertEqual(self.client.get(f"/api/resumes/{submitted.json()['resume_id']}/download").status_code, 404)
        self.client.headers.update({"Authorization": f"Bearer {candidate['access_token']}"})
        self.assertEqual(self.client.get(f"/api/applications/{submitted.json()['candidate_id']}").status_code, 200)
        self.client.headers.update({"Authorization": f"Bearer {recruiter['access_token']}"})
        self.assertEqual(self.client.get(f"/api/resumes/{submitted.json()['resume_id']}/download").status_code, 200)

    def test_invalid_upload_and_database_failure_roll_back_application_and_file(self):
        self.register()
        job = self.create_job()
        self.client.headers.pop("Authorization")
        self.register(role="candidate", email="casey@example.com", name="Casey Python")
        invalid = self.client.post(
            f"/api/resumes/my-upload?job_id={job['id']}",
            files={"file": ("not-a-pdf.pdf", b"not a pdf", "application/pdf")},
        )
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(self.client.get("/api/applications").json(), [])

        pdf = create_text_pdf("Casey Python", "casey@example.com", "Python SQL engineer builds Python APIs.")
        with patch(
            "backend.repositories.applications.ApplicationsRepository.create_upload_history",
            side_effect=RuntimeError("test transaction failure"),
        ):
            response = self.client.post(
                f"/api/resumes/my-upload?job_id={job['id']}",
                files={"file": ("casey.pdf", pdf, "application/pdf")},
            )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(self.client.get("/api/applications").json(), [])
        self.assertEqual(list(self.upload_path.glob("*.pdf")), [])

    def test_initialization_is_idempotent_and_preserves_rows(self):
        self.register()
        self.create_job()
        with self.test_sessions() as session:
            before_users = session.scalar(select(func.count()).select_from(UserRecord))
            before_jobs = session.execute(
                select(func.count()).select_from(CandidateRecord)
            ).scalar_one()
        initialize_database(self.engine)
        with self.test_sessions() as session:
            after_users = session.scalar(select(func.count()).select_from(UserRecord))
            after_jobs = session.execute(
                select(func.count()).select_from(CandidateRecord)
            ).scalar_one()
        self.assertEqual((before_users, before_jobs), (after_users, after_jobs))


if __name__ == "__main__":
    unittest.main()
