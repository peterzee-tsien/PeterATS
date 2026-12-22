"""Resume checks and scoring.

Every check returns a :class:`CheckResult` with a status of ``pass``,
``warn`` (half credit) or ``fail`` (no credit), an explanation and a tip.
The weights of all checks add up to 100, so the overall score is a
percentage.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Iterable

PASS, WARN, FAIL = "pass", "warn", "fail"
_CREDIT = {PASS: 1.0, WARN: 0.5, FAIL: 0.0}


@dataclass
class CheckResult:
    key: str
    name: str
    category: str
    weight: int
    status: str
    detail: str
    tip: str = ""

    @property
    def earned(self) -> float:
        return self.weight * _CREDIT[self.status]


@dataclass
class ResumeData:
    """Everything a check may need to know about a resume."""

    text: str
    page_count: int = 1
    links: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.lines = [ln.strip() for ln in self.text.splitlines() if ln.strip()]
        self.words = re.findall(r"[A-Za-z][A-Za-z'+#.-]*", self.text)
        self.lower = self.text.lower()
        # Text plus any hyperlinks embedded in the PDF (e.g. a "LinkedIn"
        # label that links to the profile URL).
        self.searchable = self.text + "\n" + "\n".join(self.links)


# --------------------------------------------------------------------------
# Patterns
# --------------------------------------------------------------------------

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
PHONE_CANDIDATE_RE = re.compile(r"(?<![\w/])\+?\(?\d[\d\s().-]{7,}\d(?![\w/])")
LINKEDIN_RE = re.compile(r"linkedin\.com/(?:in|pub)/[\w%-]+", re.IGNORECASE)
YEAR_OR_DATE_RE = re.compile(
    r"\b(?:19|20)\d{2}\b|\b\d{1,2}/\d{2,4}\b", re.IGNORECASE
)
FIRST_PERSON_RE = re.compile(r"\bI\b|\b(?i:me|my|mine|myself)\b")

SECTION_HEADINGS: dict[str, list[str]] = {
    "experience": [
        "experience", "work experience", "professional experience",
        "relevant experience", "employment", "employment history",
        "work history", "career history", "professional background",
    ],
    "education": [
        "education", "academic background", "academic history",
        "education and training", "academics", "qualifications",
    ],
    "skills": [
        "skills", "technical skills", "key skills", "core skills",
        "core competencies", "competencies", "skills and abilities",
        "technologies", "tools and technologies", "skills and interests",
    ],
    "summary": [
        "summary", "professional summary", "career summary", "profile",
        "professional profile", "objective", "career objective", "about me",
    ],
    "projects": [
        "projects", "personal projects", "selected projects",
        "academic projects", "key projects", "side projects",
    ],
    "certifications": [
        "certifications", "certificates", "certification", "licenses",
        "licenses and certifications", "certifications and licenses",
        "awards and certifications", "courses and certifications",
    ],
}

ACTION_VERBS = {
    "accelerated", "achieved", "administered", "analyzed", "architected",
    "automated", "boosted", "built", "championed", "coached", "collaborated",
    "conducted", "coordinated", "created", "cut", "decreased", "delivered",
    "deployed", "designed", "developed", "devised", "directed", "drove",
    "engineered", "enhanced", "established", "evaluated", "executed",
    "expanded", "facilitated", "founded", "generated", "grew", "guided",
    "identified", "implemented", "improved", "increased", "initiated",
    "integrated", "introduced", "launched", "led", "maintained", "managed",
    "mentored", "migrated", "modernized", "negotiated", "optimized",
    "orchestrated", "organized", "oversaw", "pioneered", "planned",
    "presented", "produced", "programmed", "proposed", "published",
    "redesigned", "reduced", "refactored", "researched", "resolved",
    "restructured", "revamped", "saved", "scaled", "secured", "simplified",
    "spearheaded", "streamlined", "strengthened", "supervised", "tested",
    "trained", "transformed", "tripled", "doubled", "won", "wrote",
}
WEAK_PHRASES = [
    "responsible for", "duties included", "worked on", "helped with",
    "assisted with", "tasked with", "in charge of",
]


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _normalize_heading(line: str) -> str:
    line = line.lower().replace("&", " and ")
    line = re.sub(r"[^a-z ]", " ", line)
    return re.sub(r"\s+", " ", line).strip()


_HEADING_LOOKUP = {
    section: {_normalize_heading(h) for h in headings}
    | {_normalize_heading(h).replace(" ", "") for h in headings}
    for section, headings in SECTION_HEADINGS.items()
}


def find_section(data: ResumeData, section: str) -> str:
    """Return PASS if a clear heading exists, WARN if the word is merely
    mentioned somewhere, FAIL otherwise."""
    lookup = _HEADING_LOOKUP[section]
    for line in data.lines:
        if len(line) > 45:
            continue
        norm = _normalize_heading(line)
        if norm in lookup or norm.replace(" ", "") in lookup:
            return PASS
    root = section.rstrip("s")[:9]  # "experience"->"experienc", "skills"->"skill"
    if root in data.lower:
        return WARN
    return FAIL


def find_phone_numbers(text: str) -> list[str]:
    phones = []
    for match in PHONE_CANDIDATE_RE.finditer(text):
        candidate = match.group(0).strip()
        digits = re.sub(r"\D", "", candidate)
        if not 10 <= len(digits) <= 15:
            continue
        # Skip date ranges such as "2019 - 2023 2024".
        if YEAR_OR_DATE_RE.fullmatch(candidate.split()[0]) and " - " in candidate:
            continue
        phones.append(candidate)
    return phones


def _status(value: float, pass_at: float, warn_at: float) -> str:
    if value >= pass_at:
        return PASS
    if value >= warn_at:
        return WARN
    return FAIL


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------

CONTACT, SECTIONS, CONTENT = "Contact information", "Sections", "Content & formatting"


def check_email(d: ResumeData) -> CheckResult:
    found = EMAIL_RE.search(d.searchable)
    return CheckResult(
        "email", "Email address", CONTACT, 12, PASS if found else FAIL,
        f"Found {found.group(0)}" if found else "No email address detected.",
        "" if found else "Add a professional email address near the top of your resume.",
    )


def check_phone(d: ResumeData) -> CheckResult:
    phones = find_phone_numbers(d.text)
    return CheckResult(
        "phone", "Phone number", CONTACT, 10, PASS if phones else FAIL,
        f"Found {phones[0]}" if phones else "No phone number detected.",
        "" if phones else "Add a phone number, including the area/country code.",
    )


def check_linkedin(d: ResumeData) -> CheckResult:
    found = LINKEDIN_RE.search(d.searchable)
    if found:
        return CheckResult("linkedin", "LinkedIn profile", CONTACT, 8, PASS,
                           f"Found {found.group(0)}")
    if "linkedin" in d.lower:
        return CheckResult(
            "linkedin", "LinkedIn profile", CONTACT, 8, WARN,
            "LinkedIn is mentioned, but no profile URL was found.",
            "Write out the full URL (linkedin.com/in/your-name) so ATS can read it.",
        )
    return CheckResult("linkedin", "LinkedIn profile", CONTACT, 8, FAIL,
                       "No LinkedIn profile detected.",
                       "Add your LinkedIn URL (linkedin.com/in/your-name).")


def _section_check(key: str, name: str, weight: int, tip: str) -> Callable[[ResumeData], CheckResult]:
    def check(d: ResumeData) -> CheckResult:
        status = find_section(d, key)
        detail = {
            PASS: f"Clear \u201c{name}\u201d section heading found.",
            WARN: f"\u201c{name}\u201d is mentioned but there is no clear section heading.",
            FAIL: f"No \u201c{name}\u201d section found.",
        }[status]
        if status == WARN:
            tip_text = f"Use a standard heading such as \u201c{name}\u201d on its own line."
        else:
            tip_text = tip if status == FAIL else ""
        return CheckResult(key, f"{name} section", SECTIONS, weight, status, detail, tip_text)

    check.__name__ = f"check_{key}"
    return check


check_experience = _section_check(
    "experience", "Experience", 12,
    "Add a work experience section listing roles, companies and dates.")
check_education = _section_check(
    "education", "Education", 10,
    "Add an education section with your degree, school and graduation year.")
check_skills = _section_check(
    "skills", "Skills", 7,
    "Add a skills section \u2014 ATS systems match these directly against job requirements.")
check_summary = _section_check(
    "summary", "Summary", 3,
    "Consider a 2\u20133 line summary at the top tailored to the role you want.")


def check_projects_or_certs(d: ResumeData) -> CheckResult:
    statuses = {find_section(d, "projects"), find_section(d, "certifications")}
    status = PASS if PASS in statuses else WARN if WARN in statuses else FAIL
    detail = {
        PASS: "Projects or certifications section found.",
        WARN: "Projects/certifications are mentioned but have no clear heading.",
        FAIL: "No projects or certifications section found.",
    }[status]
    tip = "" if status == PASS else (
        "Optional, but a Projects or Certifications section helps you stand out.")
    return CheckResult("extras", "Projects / certifications", SECTIONS, 3, status, detail, tip)


def check_length(d: ResumeData) -> CheckResult:
    n = len(d.words)
    if 300 <= n <= 1000:
        status, tip = PASS, ""
    elif 150 <= n < 300:
        status, tip = WARN, "Your resume is short \u2014 add more detail about your impact and skills."
    elif 1000 < n <= 1400:
        status, tip = WARN, "Your resume is long \u2014 trim older or less relevant content."
    elif n < 150:
        status, tip = FAIL, ("Very little text could be read. If your PDF is a scanned image, "
                             "export it from a word processor instead so ATS can read it.")
    else:
        status, tip = FAIL, "Your resume is very long \u2014 aim for 300\u20131000 words."
    return CheckResult("length", "Length", CONTENT, 8, status,
                       f"About {n} words (ideal: 300\u20131000).", tip)


def check_pages(d: ResumeData) -> CheckResult:
    p = d.page_count
    status = PASS if p <= 2 else WARN if p == 3 else FAIL
    tip = "" if status == PASS else "Keep your resume to one or two pages."
    return CheckResult("pages", "Page count", CONTENT, 4, status,
                       f"{p} page{'s' if p != 1 else ''}.", tip)


def check_quantified(d: ResumeData) -> CheckResult:
    count = 0
    for line in d.lines:
        if EMAIL_RE.search(line) or find_phone_numbers(line):
            continue
        stripped = YEAR_OR_DATE_RE.sub("", line)
        if re.search(r"\d", stripped):
            count += 1
    status = _status(count, 5, 2)
    tip = "" if status == PASS else (
        "Quantify your achievements, e.g. \u201cReduced load time by 40%\u201d "
        "or \u201cManaged a $50K budget\u201d.")
    return CheckResult("metrics", "Quantified achievements", CONTENT, 10, status,
                       f"{count} line{'s' if count != 1 else ''} with numbers or metrics.", tip)


def check_action_verbs(d: ResumeData) -> CheckResult:
    words = set(re.findall(r"[a-z]+", d.lower))
    used = sorted(words & ACTION_VERBS)
    weak = [p for p in WEAK_PHRASES if p in d.lower]
    status = _status(len(used), 8, 4)
    if weak and status == PASS:
        status = WARN
    detail = f"{len(used)} strong action verb{'s' if len(used) != 1 else ''} used"
    more = ", \u2026" if len(used) > 6 else ""
    detail += f" ({', '.join(used[:6])}{more})." if used else "."
    if weak:
        detail += f" Weak phrases found: {', '.join(repr(w) for w in weak)}."
    tip = "" if status == PASS else (
        "Start bullet points with strong verbs like Led, Built, Improved or Launched"
        + (" instead of phrases like \u201cresponsible for\u201d." if weak else "."))
    return CheckResult("verbs", "Action verbs", CONTENT, 9, status, detail, tip)


def check_first_person(d: ResumeData) -> CheckResult:
    count = len(FIRST_PERSON_RE.findall(d.text))
    status = PASS if count <= 2 else WARN if count <= 6 else FAIL
    tip = "" if status == PASS else (
        "Drop first-person pronouns: write \u201cLed a team of 5\u201d, not \u201cI led a team of 5\u201d.")
    return CheckResult("pronouns", "No first-person pronouns", CONTENT, 4, status,
                       f"{count} first-person pronoun{'s' if count != 1 else ''} (I, me, my).", tip)


ALL_CHECKS: list[Callable[[ResumeData], CheckResult]] = [
    check_email, check_phone, check_linkedin,
    check_experience, check_education, check_skills, check_summary, check_projects_or_certs,
    check_length, check_pages, check_quantified, check_action_verbs, check_first_person,
]
CATEGORIES = [CONTACT, SECTIONS, CONTENT]


def run_checks(data: ResumeData, checks: Iterable[Callable[[ResumeData], CheckResult]] = ALL_CHECKS) -> list[CheckResult]:
    return [check(data) for check in checks]
