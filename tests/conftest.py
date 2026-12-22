import io
import sys
from pathlib import Path

import pytest
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402

GOOD_RESUME = """Jane Doe
jane.doe@example.com | (555) 123-4567 | linkedin.com/in/janedoe
SUMMARY
Backend engineer with 5 years of experience building Python APIs and data platforms.
WORK EXPERIENCE
Software Engineer, Acme Corp 2019 - 2023
- Led migration of 12 services to Kubernetes, cutting infrastructure costs by 30%
- Built a Python data pipeline processing 2M events per day
- Improved API latency by 45% using Redis caching
- Mentored 4 junior engineers and launched a code review process
- Designed and deployed CI/CD with GitHub Actions, reducing release time to 3 hours
Junior Developer, Beta Inc 2017 - 2019
- Developed internal dashboards used by 200 employees
- Automated reporting, saving the finance team 10 hours a week
EDUCATION
B.Sc. Computer Science, State University 2013 - 2017
Technical Skills
Python, Django, PostgreSQL, Docker, Kubernetes, AWS, Redis
Projects
Analyzed and optimized open source libraries for faster test runs
"""


def make_pdf(text: str = GOOD_RESUME, pages: int = 1, link: str | None = None, filler_words: int = 250) -> bytes:
    """Build a real, text-based PDF for tests."""
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=letter)
    filler = " ".join(["Delivered reliable scalable software for customers."] * (filler_words // 6))
    for page in range(pages):
        y = 750
        lines = text.splitlines() if page == 0 else [f"Page {page + 1}"]
        if page == 0 and filler_words:
            lines += [filler[i:i + 90] for i in range(0, len(filler), 90)]
        for line in lines:
            pdf.drawString(50, y, line)
            y -= 14
        if link and page == 0:
            pdf.drawString(50, 60, "LinkedIn")
            pdf.linkURL(link, (50, 55, 110, 70))
        pdf.showPage()
    pdf.save()
    return buf.getvalue()


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()
