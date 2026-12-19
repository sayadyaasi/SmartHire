import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from moto import mock_aws

from backend.create_dynamodb_tables import create_tables
from backend.database import get_db, get_dynamodb_resource
from backend.main import app
from backend.security import hash_password, verify_password
from backend.sqlite_export import export_sqlite_to_dynamodb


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
        self.aws = mock_aws()
        self.aws.start()
        get_dynamodb_resource.cache_clear()
        create_tables()
        self.db = get_db()

        self.project_dir = tempfile.TemporaryDirectory(prefix="resumeai-test-project-")
        self.project_path = Path(self.project_dir.name)
        self.upload_path = self.project_path / "uploads"
        self.upload_path.mkdir()
        self.patches = [
            patch("backend.main.UPLOAD_DIR", self.upload_path),
            patch("backend.config.UPLOAD_DIR", self.upload_path),
            patch("backend.routes.resumes.UPLOAD_DIR", self.upload_path),
            patch("backend.config.PROJECT_ROOT", self.project_path),
            patch("backend.routes.resumes.PROJECT_ROOT", self.project_path),
            patch("backend.sqlite_export.PROJECT_ROOT", self.project_path),
            patch("backend.sqlite_export.UPLOAD_DIR", self.upload_path),
        ]
        for item in self.patches:
            item.start()

        self.client = TestClient(app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        for item in reversed(self.patches):
            item.stop()
        self.project_dir.cleanup()
        get_dynamodb_resource.cache_clear()
        self.aws.stop()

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

    def test_auth_roles_logout_and_authorization(self):
        candidate = self.register(role="candidate", email="person@example.com", name="Jordan Person")
        self.assertEqual(candidate["user"]["role"], "candidate")
        user = self.db.users.get_by_email("person@example.com")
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

        recruiter_token = recruiter_login.json()["access_token"]
        self.client.headers.update({"Authorization": f"Bearer {recruiter_token}"})
        self.assertEqual(self.client.post(
            f"/api/resumes/upload?job_id={job['id']}",
            files={"files": ("resume.pdf", pdf, "application/pdf")},
        ).status_code, 404)
        self.assertEqual(self.client.get("/api/resumes/my-files").status_code, 403)
        applications = self.client.get("/api/applications", params={"job_id": job["id"], "skill": "python", "min_score": 1})
        self.assertEqual(applications.status_code, 200)
        self.assertEqual(applications.json()[0]["name"], "Jordan Applicant")
        status_response = self.client.patch(f"/api/applications/{application_id}/status", json={"status": "shortlisted"})
        self.assertEqual(status_response.json()["status"], "shortlisted")
        self.assertEqual(self.client.patch(
            f"/api/applications/{application_id}/status",
            json={"status": "hired"},
        ).json()["status"], "hired")
        dashboard = self.client.get("/api/dashboard").json()
        self.assertEqual(dashboard["total_candidates"], 1)
        self.assertEqual(dashboard["total_resumes"], 1)
        self.assertEqual(dashboard["shortlisted_candidates"], 0)
        self.assertEqual(dashboard["hired_candidates"], 1)
        self.assertEqual(dashboard["total_jobs"], 1)
        self.assertGreater(dashboard["average_match_score"], 0)

        self.client.headers.update({"Authorization": f"Bearer {candidate_token}"})
        self.assertEqual(self.client.get(f"/api/applications/{application_id}").json()["status"], "hired")
        self.assertEqual(self.client.get("/api/dashboard").status_code, 403)
        self.client.headers.update({"Authorization": f"Bearer {recruiter_token}"})
        download = self.client.get(f"/api/resumes/{resume_id}/download")
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download.content, pdf)
        self.assertEqual(recruiter["user"]["role"], "recruiter")

    def test_candidate_can_only_read_and_download_own_application(self):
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
        duplicate = self.client.post(
            f"/api/resumes/my-upload?job_id={job['id']}",
            files={"file": ("another.pdf", pdf, "application/pdf")},
        )
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(len(self.client.get("/api/resumes/mine").json()), 1)
        self.assertEqual(len(self.client.get("/api/resumes/history").json()), 1)
        self.assertEqual(self.client.get(f"/api/resumes/{submitted.json()['resume_id']}/download").status_code, 200)
        self.assertEqual(self.client.get("/api/resumes/my-files").status_code, 200)
        self.assertEqual(self.client.patch(
            f"/api/candidates/{submitted.json()['candidate_id']}/status",
            json={"status": "hired"},
        ).status_code, 403)

        other = self.register(role="candidate", email="other@example.com", name="Other User")
        self.assertNotEqual(candidate["user"]["id"], other["user"]["id"])
        self.assertEqual(self.client.get("/api/resumes/mine").json(), [])
        self.assertEqual(self.client.get("/api/applications").json(), [])
        self.assertEqual(self.client.get(f"/api/applications/{submitted.json()['candidate_id']}").status_code, 404)
        self.assertEqual(self.client.get(f"/api/resumes/{submitted.json()['resume_id']}/download").status_code, 404)
        self.client.headers.update({"Authorization": f"Bearer {candidate['access_token']}"})
        self.assertEqual(self.client.get(f"/api/resumes/{submitted.json()['resume_id']}/download").status_code, 200)
        self.assertEqual(self.client.get(f"/api/applications/{submitted.json()['candidate_id']}").status_code, 200)
        self.assertEqual(self.client.get(f"/api/applications/{submitted.json()['candidate_id']}-unknown").status_code, 404)
        self.client.headers.update({"Authorization": f"Bearer {recruiter['access_token']}"})
        self.assertEqual(self.client.get(f"/api/resumes/{submitted.json()['resume_id']}/download").status_code, 200)
        self.assertEqual(self.client.get("/api/applications").json()[0]["status"], "review")

    def test_invalid_upload_and_chatbot_answers_use_records(self):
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

        pdf = create_text_pdf(
            "Casey Python",
            "casey@example.com",
            "Python SQL engineer builds Python APIs, but has no AWS experience.",
        )
        uploaded = self.client.post(
            f"/api/resumes/my-upload?job_id={job['id']}",
            files={"file": ("casey.pdf", pdf, "application/pdf")},
        )
        self.assertEqual(uploaded.status_code, 200, uploaded.text)
        self.client.headers.update({"Authorization": f"Bearer {self.register(email='recruiter2@example.com')['access_token']}"})
        self.assertEqual(self.client.get("/api/applications").json(), [])
        recruiter_token = self.client.post("/api/auth/login", json={
            "email": "recruiter@example.com",
            "password": "test-password-123",
        }).json()["access_token"]
        self.client.headers.update({"Authorization": f"Bearer {recruiter_token}"})
        questions = {
            "How many resumes have been uploaded?": "1 uploaded resume",
            "Which candidates have Python skills?": "Casey Python",
            "Which candidates are missing AWS skills?": "AWS",
            "Show candidates with scores above 0%.": "Casey Python",
            "How many candidates have been shortlisted?": "0 candidates",
        }
        for question, expected in questions.items():
            with self.subTest(question=question):
                answer = self.client.post("/api/chat", json={"question": question}).json()["answer"]
                self.assertIn(expected, answer)

    def test_sqlite_export_preserves_records_and_is_idempotent(self):
        source_path = self.project_path / "legacy.db"
        legacy_resume = self.upload_path / "legacy.pdf"
        legacy_resume.write_bytes(b"%PDF legacy fixture")
        connection = sqlite3.connect(source_path)
        connection.executescript("""
            CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT, password_hash TEXT, role TEXT, auth_version INTEGER, created_at TEXT);
            CREATE TABLE job_descriptions (id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT, description TEXT, required_skills TEXT, qualifications TEXT, experience TEXT, is_open INTEGER, created_at TEXT);
            CREATE TABLE candidates (id INTEGER PRIMARY KEY, user_id INTEGER, candidate_user_id INTEGER, job_id INTEGER, name TEXT, email TEXT, skills TEXT, qualifications TEXT, experience_years REAL, status TEXT, created_at TEXT);
            CREATE TABLE resumes (id INTEGER PRIMARY KEY, candidate_id INTEGER, filename TEXT, file_path TEXT, extracted_text TEXT, uploaded_at TEXT);
            CREATE TABLE analysis_results (id INTEGER PRIMARY KEY, candidate_id INTEGER, resume_id INTEGER, job_id INTEGER, score REAL, similarity_score REAL, skill_coverage REAL, matched_skills TEXT, missing_skills TEXT, category TEXT, analyzed_at TEXT);
            CREATE TABLE upload_history (id INTEGER PRIMARY KEY, user_id INTEGER, candidate_id INTEGER, filename TEXT, status TEXT, message TEXT, uploaded_at TEXT);
        """)
        connection.execute("INSERT INTO users VALUES (1, 'Recruiter', 'old-recruiter@example.com', ?, 'recruiter', 0, '2025-01-01T00:00:00')", (hash_password("test-password-123"),))
        connection.execute("INSERT INTO users VALUES (2, 'Candidate', 'old-candidate@example.com', ?, 'candidate', 0, '2025-01-02T00:00:00')", (hash_password("test-password-123"),))
        connection.execute("INSERT INTO job_descriptions VALUES (5, 1, 'Python Engineer', 'Python API role using AWS and SQL.', '[\"Python\", \"AWS\"]', '', '3 years', 1, '2025-01-03T00:00:00')")
        connection.execute("INSERT INTO candidates VALUES (8, 1, 2, 5, 'Legacy Candidate', 'legacy-candidate@example.com', '[\"Python\"]', '[]', 3.5, 'review', '2025-01-04T00:00:00')")
        connection.execute("INSERT INTO resumes VALUES (10, 8, 'legacy.pdf', ?, 'Python and AWS experience.', '2025-01-04T00:00:00')", (str(legacy_resume),))
        connection.execute("INSERT INTO analysis_results VALUES (11, 8, 10, 5, 72.3, 0.6, 0.8, '[\"Python\"]', '[\"AWS\"]', 'review_required', '2025-01-04T00:00:00')")
        connection.execute("INSERT INTO upload_history VALUES (12, 1, 8, 'legacy.pdf', 'processed', 'Imported analysis', '2025-01-04T00:00:00')")
        connection.commit()
        connection.close()

        counts = export_sqlite_to_dynamodb(source_path, self.db)
        self.assertEqual(counts["users"], {"sqlite": 2, "dynamodb": 2})
        self.assertEqual(counts["jobs"], {"sqlite": 1, "dynamodb": 1})
        self.assertEqual(counts["applications"], {"sqlite": 1, "dynamodb": 1})
        self.assertEqual(counts["resumes"], {"sqlite": 1, "dynamodb": 1})
        self.assertEqual(counts["analyses"], {"sqlite": 1, "dynamodb": 1})
        self.assertEqual(counts["upload_history"], {"sqlite": 1, "dynamodb": 1})
        user = self.db.users.get_by_email("old-candidate@example.com")
        self.assertEqual(user.id, "2")
        self.assertEqual(user.role, "candidate")
        self.assertTrue(verify_password("test-password-123", user.password_hash))
        self.assertAlmostEqual(float(self.db.applications.get("8")["analysis"]["score"]), 72.3)
        self.assertIn("Python and AWS", self.db.resumes.get_text("10"))
        self.assertEqual(self.client.post("/api/auth/login", json={
            "email": "old-candidate@example.com",
            "password": "test-password-123",
        }).status_code, 200)

        repeated = export_sqlite_to_dynamodb(source_path, self.db)
        self.assertEqual(repeated, counts)
        check = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True)
        self.assertEqual(check.execute("SELECT COUNT(*) FROM users").fetchone()[0], 2)
        self.assertEqual(check.execute("SELECT COUNT(*) FROM candidates").fetchone()[0], 1)
        check.close()


if __name__ == "__main__":
    unittest.main()
