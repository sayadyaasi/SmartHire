# SmartHire

SmartHire is a local recruitment platform for candidates and recruiters. Candidates browse openings, apply with PDF resumes, and track their own applications. Recruiters manage jobs, review applications, download resumes, compare explainable resume matches, view statistics, and query their own records with the assistant.

## Runtime and data

- Frontend: React, Vite, Tailwind CSS, Axios, React Router.
- Backend: FastAPI, SQLAlchemy, JWT/bcrypt.
- Database: SQLite. The default database is `resumeai.db` in the project root.
- Resume files: local filesystem. The default folder is `uploads\\`.
- Resume analysis: PyPDF text extraction and scikit-learn TF-IDF/cosine similarity plus required-skill coverage.

The backend uses the existing SQLite schema and records; startup uses SQLAlchemy `create_all` and does not recreate or clear an existing database. Startup also checks for duplicate account emails and duplicate candidate/job applications before adding safe unique indexes. If existing rows conflict, startup stops with an explicit error and preserves the rows for manual review.

The existing local accounts, password hashes, jobs, candidate/application records, resume metadata, analysis results, upload history, and PDF files remain in place. DynamoDB provisioning/export commands are retired. This migration does not read or export inaccessible AWS DynamoDB records. If AWS has records not present in the local database, an authorized export must be provided and verified separately before those records can be preserved locally.

## Back up before changes

From PowerShell in `D:\\SmartHire`, make a new backup folder and copy both the database and all uploaded files. Keep every existing backup:

```powershell
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$backup = Join-Path 'migration-backups' "manual-$stamp"
New-Item -ItemType Directory -Path $backup
Copy-Item .\resumeai.db (Join-Path $backup 'resumeai.db')
Copy-Item .\uploads (Join-Path $backup 'uploads') -Recurse
```

The SQLAlchemy migration work also created a verified backup under `migration-backups\\pre-sqlalchemy-*`; retain it and the original files.

## Setup on Windows

Check Python and Node:

```powershell
.\.venv\Scripts\python.exe --version
node --version
npm.cmd --version
```

Install backend and frontend dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
Set-Location frontend
npm.cmd install
Set-Location ..
```

Do not overwrite an existing `.env`. If there is no `.env`, copy the example and set a unique `JWT_SECRET_KEY`:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

`DATABASE_PATH` and `UPLOAD_DIR` may be absolute paths. Relative paths resolve from the project root. Keep the database and uploads outside public/static frontend directories.

## Start locally

Open two PowerShell terminals in `D:\\SmartHire`.

Backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Or use the local launcher:

```powershell
.\.venv\Scripts\python.exe -m backend.run_local
```

Frontend:

```powershell
Set-Location frontend
npm.cmd run dev
```

Open:

- Frontend: <http://localhost:5173>
- API: <http://localhost:8000>
- Health: <http://localhost:8000/api/health>
- Swagger: <http://localhost:8000/docs>

The API initializes the existing SQLite database on startup. It does not need AWS credentials, DynamoDB, Moto, or internet access to process local resumes.

## Complete workflow

1. Register a recruiter and create an opening with its description and required skills.
2. Register a candidate, sign in, browse the opening, and apply with a text-based PDF (maximum 10 MB by default).
3. Review the application in the recruiter **Applications** or **Candidate Rankings** section; update its status and download the PDF.
4. Sign in as the candidate to view only their own application history and resume.

Scanned/image-only PDFs are not OCR processed. Match scores are advisory decision-support values and do not automatically determine hiring outcomes.

## Tests and build

From the project root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend\tests -v
Set-Location frontend
npm.cmd run build
Set-Location ..
```

The API tests use isolated temporary SQLite databases and upload folders. They do not modify `resumeai.db`, its backups, or the real `uploads\\` directory.

## EC2 persistence

No EC2 deployment scripts, infrastructure configuration, or local SSH identity were found during inspection, so deployment has not been verified. For a future deployment, configure `DATABASE_PATH` and `UPLOAD_DIR` to directories on persistent instance storage, restrict filesystem permissions, back up both locations, and keep them outside the web server's public document root. Do not treat files in an ephemeral deployment directory as durable.

## Important files

- `backend/database.py`: SQLAlchemy engine, safe initialization, SQLite sessions.
- `backend/models.py`: SQLAlchemy models mapped to the existing SQLite tables.
- `backend/repositories/`: SQLAlchemy-backed data access.
- `backend/routes/`: authenticated APIs for users, jobs, applications, resumes, dashboard, and chat.
- `backend/ranking.py`, `backend/resume_parser.py`: resume analysis and PDF text extraction.
- `frontend/src/pages/`: recruiter and candidate views.
- `frontend/src/services/api.js`: Axios API client.
