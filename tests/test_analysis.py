import io

from ats import analyze, read_pdf
from ats.checks import FAIL, PASS, WARN, ResumeData, find_phone_numbers, find_section, run_checks
from ats.keywords import contains_keyword, extract_keywords, match_keywords
from ats.parser import ResumeParseError
from conftest import GOOD_RESUME, make_pdf

import pytest


def results_by_key(text, **kw):
    return {r.key: r for r in run_checks(ResumeData(text=text, **kw))}


# ----------------------------------------------------------------- contact

def test_contact_details_found_in_multiline_text():
    # The original regexes were anchored with ^...$ and never matched real resumes.
    r = results_by_key(GOOD_RESUME)
    assert r["email"].status == PASS
    assert r["phone"].status == PASS
    assert r["linkedin"].status == PASS


@pytest.mark.parametrize("phone", [
    "555-123-4567", "(555) 123-4567", "+1 555 123 4567", "+44 20 7946 0958", "555.123.4567",
])
def test_phone_formats(phone):
    assert find_phone_numbers(f"Call me: {phone} anytime")


@pytest.mark.parametrize("text", ["2019 - 2023", "Jan 2019 - Dec 2023", "GPA 3.9/4.0", "12345"])
def test_phone_false_positives(text):
    assert not find_phone_numbers(text)


def test_linkedin_mentioned_without_url_is_warning():
    assert results_by_key("LinkedIn: janedoe")["linkedin"].status == WARN


def test_linkedin_from_pdf_hyperlink():
    r = results_by_key("Jane LinkedIn", links=["https://www.linkedin.com/in/jane"])
    assert r["linkedin"].status == PASS


# ---------------------------------------------------------------- sections

@pytest.mark.parametrize("heading", ["EXPERIENCE", "Work Experience:", "Professional Experience", "E X P E R I E N C E"])
def test_experience_headings(heading):
    assert find_section(ResumeData(text=f"Jane\n{heading}\nStuff"), "experience") == PASS


def test_section_word_mentioned_without_heading_is_warning():
    data = ResumeData(text="I have lots of experience in sales and want to grow.")
    assert find_section(data, "experience") == WARN


def test_missing_section_fails():
    assert find_section(ResumeData(text="Just a name"), "education") == FAIL


def test_skills_and_ampersand_heading():
    assert find_section(ResumeData(text="Skills & Abilities\nPython"), "skills") == PASS


# ----------------------------------------------------------------- content

def test_first_person_pronouns_penalized():
    text = "I did this. I did that. My work. I am great. I led. Me too. I win."
    assert results_by_key(text)["pronouns"].status == FAIL


def test_weak_phrases_downgrade_action_verbs():
    text = GOOD_RESUME + "\nResponsible for many things."
    r = results_by_key(text)["verbs"]
    assert r.status == WARN
    assert "responsible for" in r.detail


def test_years_alone_do_not_count_as_metrics():
    text = "Engineer 2019 - 2023\nDeveloper 2017 - 2019\nIntern 05/2016"
    assert results_by_key(text)["metrics"].status == FAIL


def test_page_count():
    assert results_by_key(GOOD_RESUME, page_count=2)["pages"].status == PASS
    assert results_by_key(GOOD_RESUME, page_count=3)["pages"].status == WARN
    assert results_by_key(GOOD_RESUME, page_count=5)["pages"].status == FAIL


# ------------------------------------------------------------------ report

def test_weights_sum_to_100():
    assert sum(r.weight for r in run_checks(ResumeData(text=""))) == 100


def test_good_resume_scores_well():
    report = analyze(GOOD_RESUME + " word" * 200)
    assert report.score >= 85
    assert report.grade == "Excellent"
    assert report.readable


def test_empty_resume_scores_poorly_and_flags_unreadable():
    report = analyze("")
    assert report.score < 20
    assert report.grade == "Poor"
    assert not report.readable
    assert len(report.top_fixes) == 3
    # top fixes are sorted by points lost
    lost = [c.weight - c.earned for c in report.top_fixes]
    assert lost == sorted(lost, reverse=True)


# ---------------------------------------------------------------- keywords

JD = """Senior Python Engineer. You will build REST APIs with Django and PostgreSQL.
Experience with AWS, Docker and Kubernetes is required. Machine learning experience a plus.
You will own machine learning pipelines. Strong communication skills. Terraform preferred."""


def test_extract_keywords_filters_filler():
    kws = extract_keywords(JD)
    assert "python" in kws and "kubernetes" in kws and "machine learning" in kws
    for filler in ("experience", "strong", "required", "you", "the"):
        assert filler not in kws
    # words already covered by a phrase are not repeated
    assert "machine" not in kws


def test_keyword_matching():
    km = match_keywords(GOOD_RESUME, JD)
    assert "python" in km.matched and "django" in km.matched
    assert "terraform" in km.missing and "machine learning" in km.missing
    assert 0 < km.score < 100


def test_contains_keyword_boundaries_and_plurals():
    assert contains_keyword("i write c++ daily", "c++")
    assert not contains_keyword("javascript", "java")
    assert contains_keyword("built rest apis", "api")
    assert contains_keyword("machine-learning models", "machine learning")


def test_no_job_description_means_no_match():
    assert analyze(GOOD_RESUME).keyword_match is None
    assert analyze(GOOD_RESUME, job_description="   ").keyword_match is None


# ------------------------------------------------------------------ parser

def test_read_pdf_reads_all_pages_and_links():
    parsed = read_pdf(io.BytesIO(make_pdf(pages=3, link="https://linkedin.com/in/jane")))
    assert parsed.page_count == 3
    assert "Page 3" in parsed.text  # the old code only read page 1
    assert "jane.doe@example.com" in parsed.text
    assert "https://linkedin.com/in/jane" in parsed.links


def test_read_pdf_rejects_garbage():
    with pytest.raises(ResumeParseError):
        read_pdf(io.BytesIO(b"%PDF-1.4 this is not really a pdf"))
