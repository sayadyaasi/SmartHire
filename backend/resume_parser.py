import re
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

SKILL_TERMS = (
    "Python", "Java", "JavaScript", "TypeScript", "C++", "C#", "SQL", "PostgreSQL",
    "MySQL", "SQLite", "MongoDB", "AWS", "Azure", "GCP", "Docker", "Kubernetes",
    "React", "Node.js", "FastAPI", "Django", "Flask", "REST API", "GraphQL",
    "Machine Learning", "Deep Learning", "NLP", "TensorFlow", "PyTorch", "Scikit-learn",
    "Pandas", "NumPy", "Git", "GitHub", "Linux", "Excel", "Power BI", "Tableau", "HTML", "CSS",
    "Agile", "Communication", "Project Management",
)
EMAIL_PATTERN = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)


def extract_pdf_text(content: bytes) -> str:
    if not content.startswith(b"%PDF-"):
        raise ValueError("The uploaded file is not a valid PDF.")
    try:
        reader = PdfReader(BytesIO(content), strict=True)
        text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    except Exception as exc:
        raise ValueError("The PDF could not be read. Please upload a valid, text-based PDF.") from exc
    if not text:
        raise ValueError("No selectable text was found in the PDF. Scanned PDFs require OCR and are not supported.")
    return text


def extract_email(text: str) -> str | None:
    match = EMAIL_PATTERN.search(text)
    return match.group(0).lower() if match else None


def extract_name(text: str) -> str | None:
    for line in text.splitlines()[:12]:
        value = re.sub(r"\s+", " ", line).strip(" \t|,;:-")
        if not value or "@" in value or len(value) > 90:
            continue
        words = value.split()
        if 2 <= len(words) <= 5 and all(any(char.isalpha() for char in word) for word in words):
            if not any(term in value.lower() for term in ("resume", "curriculum vitae", "experience", "skills")):
                return value
    return None


def extract_skills(text: str) -> list[str]:
    found = []
    for skill in SKILL_TERMS:
        plural_suffix = r"s?" if skill == "REST API" else ""
        pattern = rf"(?<!\w){re.escape(skill)}{plural_suffix}(?!\w)"
        matches = list(re.finditer(pattern, text, flags=re.IGNORECASE))
        if any(
            not re.search(
                r"(?:\bno|\bwithout|\black of|\bnot(?: experienced)?(?: in| with)?)\s*$",
                text[max(0, match.start() - 30):match.start()],
                flags=re.IGNORECASE,
            )
            for match in matches
        ):
            found.append(skill)
    return sorted(found, key=str.casefold)


def filename_name(filename: str) -> str:
    name = Path(filename).stem.replace("_", " ").replace("-", " ").strip()
    return re.sub(r"\s+", " ", name)[:180] or "Applicant"
