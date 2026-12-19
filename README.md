# ResumeAI

ResumeAI is a recruitment platform for recruiters and candidates. DynamoDB stores application data; candidate PDF files remain on the local filesystem. Recruiters manage job openings, receive candidate-submitted applications, compare resumes using TF-IDF/cosine similarity and required-skill coverage, and ask data-backed questions. Candidates browse active jobs, apply with their own PDF resumes, and see only their own application history and resume files. Hiring decisions remain human-led; match percentages are advisory signals.

The backend connects to Amazon DynamoDB using the standard AWS credential provider chain (an AWS CLI profile for local development or an IAM role on EC2). It does not contain AWS access keys. PDF files are not uploaded to S3.

## Requirements

- Windows 10/11
- Python 3.12 (the setup commands use the Python launcher to choose 3.12)
- Node.js and npm

Check the installed tools from PowerShell:

```powershell
py -3.12 --version
node --version
npm.cmd --version
```

If Python 3.12 is not installed, install it from [python.org](https://www.python.org/downloads/). If `node` or `npm.cmd` is missing, install the Node.js LTS package from [nodejs.org](https://nodejs.org/) or use:

```powershell
winget install OpenJS.NodeJS.LTS
```

Restart VS Code after installing Node.js. If PowerShell blocks `npm.ps1`, use `npm.cmd` as shown below.

## First-time setup

Open a PowerShell terminal in the project folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Set-Location frontend
npm.cmd install
Set-Location ..
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit `.env` and set `JWT_SECRET_KEY` to a long, unique local secret. Do not share or commit that file. Defaults are intended only for local development.

## DynamoDB setup

The backend uses four DynamoDB tables and does not create AWS resources automatically:

| Table | Partition key | Sort key | Access indexes |
|---|---|---|---|
| `resumeai-users` | `email` | `SK` (`PROFILE`) | `user-id-index` |
| `resumeai-jobs` | `job_id` | `SK` (`JOB`) | `recruiter-created-index`, `open-created-index` |
| `resumeai-resumes` | `resume_id` | `SK` (`RESUME` or ordered `TEXT#...`) | `application-uploaded-index`, `candidate-uploaded-index` |
| `resumeai-applications` | `application_id` | `SK` (`APPLICATION`, `ANALYSIS#...`, or `ACTIVITY#...`) | `candidate-submitted-index`, `recruiter-created-index`, `recruiter-status-index`, `recruiter-score-index`, `job-score-index` |

Change table names in `.env` only if you provision matching names. The table creation script uses on-demand billing, creates only missing tables, and leaves existing tables untouched.

1. Install the AWS CLI and configure a local profile. The profile stores credentials in your Windows AWS configuration directory, not in this project:

```powershell
aws --version
aws configure --profile resumeai-dev
$env:AWS_PROFILE = "resumeai-dev"
aws sts get-caller-identity
```

Use an IAM identity restricted to the four named tables. Backend runtime access needs `DescribeTable`, `GetItem`, `PutItem`, `UpdateItem`, `DeleteItem`, `Query`, `Scan`, `BatchWriteItem`, and `TransactWriteItems`. Table provisioning also needs `CreateTable`, `ListTables`, and `DescribeTable`.

2. Set `AWS_REGION` in `.env` to the region that will hold the tables, then create the four tables:

```powershell
.\.venv\Scripts\python.exe -m backend.create_dynamodb_tables
```

3. Before exporting existing data, make sure your SQLite database and `uploads\` backup are available. A timestamped backup was created during this migration work in `migration-backups\pre-dynamodb-*`; keep it and the original `resumeai.db` untouched until cutover is approved. The exporter opens SQLite read-only and never deletes or alters it.

```powershell
$env:AWS_PROFILE = "resumeai-dev"
.\.venv\Scripts\python.exe -m backend.migrate_sqlite_to_dynamodb --source .\resumeai.db
```

The exporter preserves account IDs, roles, password hashes, auth versions, job/application/resume IDs, analyses, upload history, extracted resume text, and local PDF references. It verifies source/target record counts and can be safely rerun. If preflight finds broken links or resume files outside `uploads\`, it stops before writing. Do not delete the SQLite database or its backup after export.

For local DynamoDB Local, run it on port `8001` so it does not conflict with the FastAPI port, then set `DYNAMODB_ENDPOINT_URL=http://localhost:8001`, `AWS_REGION=us-east-1`, and local-only dummy credentials in your shell; never commit them. Use a separate empty test table-name prefix, not production tables. Backend tests use Moto and do not call AWS.

## Run locally

Open two PowerShell terminals in the project root. Set the profile in the backend terminal before starting it:

Backend:

```powershell
$env:AWS_PROFILE = "resumeai-dev"
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend:

```powershell
Set-Location frontend
npm.cmd run dev
```

Open:

- Frontend: <http://localhost:5173>
- API: <http://localhost:8000>
- API health: <http://localhost:8000/api/health>
- Swagger: <http://localhost:8000/docs>

Register with the correct account role. Recruiters create jobs and review applications in **Applications** or **Candidate Rankings**. Candidates browse openings, apply with a PDF, and track their own applications and resumes.

The recruiter sidebar contains Dashboard, Job Openings, Applications, Candidate Rankings, AI Assistant, and Settings. The candidate sidebar contains Dashboard, Browse Jobs, My Applications, My Resumes, Profile, and Settings.

## Resume processing and matching

PDF files must contain selectable text; scanned/image-only resumes are not OCR processed. Each upload is validated as a PDF and limited to 10 MB by default. Change `MAX_UPLOAD_MB` in `.env` if needed. The parser extracts text with pypdf and best-effort names, emails, and supported skills. A match score combines TF-IDF/cosine text similarity and required-skill coverage; if no skills are specified, the textual similarity is used. Score bands are explanatory only, never automatic hiring decisions.

To create a sample test resume, write a fictional name, email, skills, and experience in Word or another editor, then save/export it as a text-based PDF. Create a role with relevant required skills, register as a candidate, and apply to that opening with the PDF. Resume uploads are candidate-only; recruiters receive submitted applications automatically.

## Tests and build

From the project root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s backend\tests -v
Set-Location frontend
npm.cmd run build
Set-Location ..
```

Backend tests use Moto's in-memory DynamoDB and temporary upload/source folders; they do not read or modify your AWS tables, SQLite database, or project uploads.

## Important files

- `backend/main.py`: FastAPI app and DynamoDB table health check at startup.
- `backend/database.py`, `backend/repositories\`: Boto3 access and the four-table data layer.
- `backend/create_dynamodb_tables.py`: Explicitly provision missing DynamoDB tables.
- `backend/sqlite_export.py`, `backend/migrate_sqlite_to_dynamodb.py`: Read-only, idempotent SQLite export and count verification.
- `backend/security.py`, `backend/routes/auth.py`: bcrypt password hashing, JWT authentication and role checks.
- `backend/resume_parser.py`, `backend/ranking.py`, `backend/routes/resumes.py`: local PDF extraction, skill parsing, file access control and matching.
- `backend/chatbot.py`: recruiter-only answers based on the authenticated recruiter's database records.
- `backend/routes/`: APIs for authentication, jobs, applications, candidate-owned resume uploads, dashboard metrics and chat.
- `frontend/src/pages/`: recruiter and candidate user interfaces.
- `frontend/src/services/api.js`: Axios API client and bearer-token handling.
- `.env.example`: AWS region/table settings and safe application defaults.

## Data safety

Do not delete `resumeai.db`, the migration backup, or files in `uploads\` until DynamoDB export and real application checks are complete. Back up `uploads\` regularly because PDFs remain local and are not replicated to DynamoDB or S3. Deleting a job and its applications is not exposed as a normal UI action; close an opening to stop new applications while retaining its history.

## Future cloud phase

S3, SNS, EC2 provisioning, and other AWS services are not configured by this change. Local PDF storage is not durable across ephemeral EC2 instances; adopt shared durable storage such as S3 only as a separately reviewed future step.
