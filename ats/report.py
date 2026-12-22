"""Combine checks (and optional keyword matching) into a single report."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .checks import CATEGORIES, FAIL, PASS, WARN, CheckResult, ResumeData, run_checks
from .keywords import KeywordMatch, match_keywords

MIN_READABLE_WORDS = 50


@dataclass
class CategorySummary:
    name: str
    checks: list[CheckResult]

    @property
    def earned(self) -> float:
        return sum(c.earned for c in self.checks)

    @property
    def possible(self) -> int:
        return sum(c.weight for c in self.checks)

    @property
    def percent(self) -> int:
        return round(100 * self.earned / self.possible) if self.possible else 0


@dataclass
class Report:
    score: int
    grade: str
    summary: str
    categories: list[CategorySummary]
    word_count: int
    page_count: int
    readable: bool
    keyword_match: Optional[KeywordMatch] = None

    @property
    def checks(self) -> list[CheckResult]:
        return [c for cat in self.categories for c in cat.checks]

    @property
    def top_fixes(self) -> list[CheckResult]:
        """The issues worth the most points, biggest first."""
        issues = [c for c in self.checks if c.status != PASS]
        return sorted(issues, key=lambda c: c.weight - c.earned, reverse=True)[:3]

    def counts(self) -> dict[str, int]:
        return {s: sum(1 for c in self.checks if c.status == s) for s in (PASS, WARN, FAIL)}


def grade_for(score: int) -> tuple[str, str]:
    if score >= 85:
        return "Excellent", "Your resume is in great shape for applicant tracking systems."
    if score >= 70:
        return "Good", "Your resume should pass most ATS filters \u2014 a few tweaks will make it stronger."
    if score >= 50:
        return "Needs work", "Your resume may be filtered out by some ATS systems. Fix the issues below."
    return "Poor", "Your resume is likely to be rejected by ATS systems. Start with the top fixes below."


def analyze(
    text: str,
    page_count: int = 1,
    links: Optional[list[str]] = None,
    job_description: str = "",
) -> Report:
    data = ResumeData(text=text, page_count=page_count, links=links or [])
    results = run_checks(data)
    categories = [
        CategorySummary(name, [r for r in results if r.category == name]) for name in CATEGORIES
    ]
    score = round(sum(r.earned for r in results))
    readable = len(data.words) >= MIN_READABLE_WORDS
    grade, summary = grade_for(score)
    if not readable:
        summary = ("We could barely read any text from this PDF. It may be a scanned image, "
                   "which most ATS systems cannot read at all.")

    keyword_match = None
    if job_description.strip():
        keyword_match = match_keywords(text, job_description)
        if not keyword_match.keywords:
            keyword_match = None

    return Report(
        score=score, grade=grade, summary=summary, categories=categories,
        word_count=len(data.words), page_count=page_count, readable=readable,
        keyword_match=keyword_match,
    )


__all__ = ["analyze", "Report", "CategorySummary", "grade_for", "PASS", "WARN", "FAIL"]
