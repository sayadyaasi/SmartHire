# SmartHire

SmartHire is a recruitment platform for candidates and recruiters. Candidates can browse job openings, apply with PDF resumes, and track their applications. Recruiters can manage jobs, review applications, download resumes, compare explainable resume matches, view statistics, and query their records using the assistant.

## Runtime and technology stack

- **Frontend:** React, Vite, Tailwind CSS, Axios, React Router.
- **Backend:** FastAPI, SQLAlchemy, JWT authentication, bcrypt.
- **Database:** SQLite. The default database is `resumeai.db` in the project root.
- **Resume storage:** Local filesystem. The default folder is `uploads/`.
- **Resume analysis:** PyPDF text extraction and scikit-learn TF-IDF/cosine similarity combined with required-skill coverage.

The backend uses SQLAlchemy with the existing SQLite schema. Startup uses `create_all` and does not recreate or clear an existing database. It also checks for duplicate account emails and duplicate candidate/job applications before adding safe unique indexes. If existing records conflict, startup stops with an explicit error and preserves the records for manual review.

The existing local accounts, password hashes, jobs, candidate/application records, resume metadata, analysis results, upload history, and PDF files remain in place.

DynamoDB provisioning and export commands are retired. This migration does not read or export inaccessible AWS DynamoDB records. If AWS has records not present in the local database, an authorized export must be provided and verified separately before those records can be preserved locally.

## Back up before changes

From PowerShell in `D:\SmartHire`, create a backup folder and copy the database and uploaded files. Keep existing backups.

```powershell
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$backup = Join-Path 'migration-backups' "manual-$stamp"
New-Item -ItemType Directory -Path $backup
Copy-Item .\resumeai.db (Join-Path $backup 'resumeai.db')
Copy-Item .\uploads (Join-Path $backup 'uploads') -Recurse
```

The SQLAlchemy migration work also created a verified backup under `migration-backups\pre-sqlalchemy-*`. Retain it and the original files.

## Setup on Windows

Open PowerShell in `D:\SmartHire`.

### Check Python and Node versions

```powershell
.\.venv\Scripts\python.exe --version
node --version
npm.cmd --version
```

### Install dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
Set-Location frontend
npm.cmd install
Set-Location ..
```

Do not overwrite an existing `.env` file. If one does not exist, copy the example:

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
```

Set a unique `JWT_SECRET_KEY` in `.env`.

`DATABASE_PATH` and `UPLOAD_DIR` may be absolute paths. Relative paths resolve from the project root. Keep the database and uploads outside public/static frontend directories.

## Start locally

Open two PowerShell terminals in `D:\SmartHire`.

### Backend

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8001
```

Or use the local launcher:

```powershell
.\.venv\Scripts\python.exe -m backend.run_local
```

### Frontend

In the second terminal:

```powershell
Set-Location frontend
npm.cmd run dev
```

### Open the application

- **Frontend:** http://127.0.0.1:5174/
- **Backend API:** http://127.0.0.1:8001/
- **Health check:** http://127.0.0.1:8001/api/health
- **Swagger API documentation:** http://127.0.0.1:8001/docs

The frontend development server may select another port if `5174` is already in use. Use the URL displayed by Vite in that case.

The API initializes the existing SQLite database on startup. Local resume processing does not require AWS credentials, DynamoDB, Moto, or an internet connection.

## Complete application workflow

1. Register a recruiter and create a job opening with its description and required skills.
2. Register a candidate, sign in, browse available openings, and apply with a text-based PDF resume (maximum 10 MB by default).
3. The recruiter reviews applications in the Applications or Candidate Rankings section.
4. The recruiter reviews resume matches, matched skills, missing skills, and downloads resumes.
5. The recruiter updates application statuses, such as Review, Shortlisted, Rejected, or Hired.
6. The candidate signs in to view their own application history and status.

Scanned/image-only PDFs are not OCR processed. Match scores are advisory decision-support values and do not automatically determine hiring outcomes.

## Tests and production build

Run backend tests from the project root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend\tests -v
```

Build the frontend:

```powershell
Set-Location frontend
npm.cmd run build
Set-Location ..
```

The API tests use isolated temporary SQLite databases and upload folders. They do not modify `resumeai.db`, its backups, or the real `uploads/` directory.

## AWS EC2 Deployment

SmartHire is deployed on an AWS EC2 instance running Amazon Linux 2023 in the Mumbai region.

### Deployment architecture

- **Frontend:** React production build served by Nginx.
- **Backend:** FastAPI served by Uvicorn through a systemd service.
- **Reverse proxy:** Nginx forwards `/api/` requests to the backend on `127.0.0.1:8000`.
- **Database:** SQLite.
- **Resume storage:** Local filesystem on the EC2 instance.
- **Process management:** systemd automatically starts and restarts the backend service.

### Deployment URL

- **Application:** http://3.107.154.64/
- **API health check:** http://3.107.154.64/api/health

### Deployment verification

The deployed application was tested through the complete recruiter–candidate workflow:

1. Recruiter registration and login.
2. Job creation.
3. Candidate registration and login.
4. Resume upload and job application.
5. Resume analysis and AI matching.
6. Candidate rankings and matched/missing skills.
7. Recruiter shortlisting.
8. Candidate application-status verification.

The deployed application uses SQLite and local filesystem storage. The EC2 database is separate from the Windows development database.

## Important project files

- `backend/database.py`: SQLAlchemy engine, safe initialization, and SQLite sessions.
- `backend/models.py`: SQLAlchemy models mapped to the existing SQLite tables.
- `backend/repositories/`: SQLAlchemy-backed data access.
- `backend/routes/`: Authenticated APIs for users, jobs, applications, resumes, dashboard, and chat.
- `backend/ranking.py`: Resume ranking and matching logic.
- `backend/resume_parser.py`: PDF text extraction.
- `frontend/src/pages/`: Recruiter and candidate views.
- `frontend/src/services/api.js`: Axios API client.

## Limitations

- Scanned/image-only PDFs are not OCR processed.
- Resume match scores are advisory and should not replace human review.
- Resume files and the SQLite database are stored on the local filesystem.
- The EC2 deployment currently uses an HTTP IP address rather than a domain with HTTPS.
