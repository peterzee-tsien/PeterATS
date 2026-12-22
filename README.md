# PeterATS

A free, open-source resume checker that shows how your CV looks to an
**Applicant Tracking System (ATS)** — the software most companies use to
filter resumes before a human reads them.

Upload a PDF and get:

- **A score out of 100** with a grade (Excellent / Good / Needs work / Poor)
- **A breakdown by category** — contact information, sections, and content & formatting
- **Top fixes**, ranked by how many points each one is worth
- **Job matching** *(optional)* — paste a job posting to see which of its key terms your resume is missing

Files are processed in memory and never stored.

## What it checks

| Category | Check | Points |
| --- | --- | --- |
| Contact information | Email address | 12 |
| | Phone number (US & international formats) | 10 |
| | LinkedIn profile URL (also detects clickable links inside the PDF) | 8 |
| Sections | Experience | 12 |
| | Education | 10 |
| | Skills | 7 |
| | Summary / profile | 3 |
| | Projects or certifications | 3 |
| Content & formatting | Length (300–1000 words) | 8 |
| | Quantified achievements (numbers, %, $) | 10 |
| | Strong action verbs, no weak phrases like "responsible for" | 9 |
| | No first-person pronouns | 4 |
| | One or two pages | 4 |

Each check passes (full points), warns (half points) or fails (no points).
Section checks look for a real heading line — just mentioning the word
somewhere only earns a warning.

The resume is also flagged if almost no text can be extracted, which
usually means the PDF is a scanned image that ATS software can't read.

## Running locally

Requires Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py                    # http://127.0.0.1:5000
```

Set `FLASK_DEBUG=1` for auto-reload, or `PORT=8000` to change the port.
For production, use a WSGI server: `gunicorn app:app`.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

Tests build real PDFs with `reportlab`, so parsing is covered end to end.
They also run on GitHub Actions for every push and pull request.

## Project layout

```
app.py              Flask routes, upload validation, error handling
ats/
  parser.py         PDF text + hyperlink extraction (all pages)
  checks.py         Individual checks and their weights
  keywords.py       Job description keyword extraction & matching
  report.py         Combines everything into a scored report
templates/          Jinja templates (base, home/upload, result, error)
static/css/         Stylesheet
tests/              pytest suite
notebooks/          The original prototype notebook
```

## Using the analyzer from Python

```python
from ats import analyze, read_pdf

with open("resume.pdf", "rb") as f:
    parsed = read_pdf(f)

report = analyze(parsed.text, parsed.page_count, parsed.links,
                 job_description="...optional job posting...")
print(report.score, report.grade)
for check in report.top_fixes:
    print(f"- {check.name}: {check.tip}")
```
