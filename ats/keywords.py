"""Job-description keyword matching.

Extracts the most important terms from a job description (frequent
single words and repeated two-word phrases, ignoring filler words) and
checks which of them appear in the resume.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

STOPWORDS = set("""
a about above across after again against all almost along also although always am among an and any
are around as at be because been before being below between both but by can could did do does doing
done down during each either else etc even ever every few for from further get gets getting give given
go going good great had has have having he her here hers him his how however i if in into is it its
itself just keep least less let like likely made make makes making many may me might more most much
must my near need needs new no nor not now of off often on once one only or other others our ours out
over own per please plus quite rather really same see seeking several shall she should since so some
such than that the their theirs them then there these they this those though through thus to too
toward under until up upon us use used using very via want was way we well were what whatever when
where whether which while who whom whose why will with within without would yet you your yours
ability able applicant applicants apply candidate candidates company day days role roles position
positions job jobs join joining looking opportunity opportunities team teams work working works year
years experience experienced strong excellent preferred required requirements requirement responsibilities
responsibility qualifications qualification including include includes plus ideal ideally minimum
knowledge understanding skills skill familiarity familiar proficiency proficient demonstrated proven
related relevant across within environment based level equivalent degree etc e.g i.e eg ie
benefits salary equal employer status gender race religion orientation disability veteran national origin
""".split())

TOKEN_RE = re.compile(r"[a-z][a-z0-9+#.\-/]*[a-z0-9+#]|[a-z]")


@dataclass
class KeywordMatch:
    keywords: list[str]
    matched: list[str]
    missing: list[str]

    @property
    def score(self) -> int:
        if not self.keywords:
            return 0
        return round(100 * len(self.matched) / len(self.keywords))


def _tokens(text: str) -> list[list[str]]:
    """Tokenize into sentences/lines of lowercase tokens."""
    chunks = re.split(r"[\n.;:!?•·\u2022()\[\]]+(?:\s|$)|[\n;!?•·\u2022()\[\]]", text.lower())
    result = []
    for chunk in chunks:
        toks = [t.strip(".-/") for t in TOKEN_RE.findall(chunk)]
        result.append([t for t in toks if t])
    return result


def _is_keyword(token: str) -> bool:
    return (
        token not in STOPWORDS
        and (len(token) > 2 or token in {"c#", "c++", "go", "ai", "ml", "ui", "ux", "qa", "r"})
        and not token.isdigit()
    )


def extract_keywords(job_description: str, limit: int = 30) -> list[str]:
    """Return up to *limit* important keywords/phrases, most relevant first."""
    unigrams: Counter[str] = Counter()
    bigrams: Counter[str] = Counter()
    first_seen: dict[str, int] = {}
    position = 0
    for sentence in _tokens(job_description):
        for i, tok in enumerate(sentence):
            position += 1
            if not _is_keyword(tok):
                continue
            unigrams[tok] += 1
            first_seen.setdefault(tok, position)
            if i + 1 < len(sentence) and _is_keyword(sentence[i + 1]):
                phrase = f"{tok} {sentence[i + 1]}"
                bigrams[phrase] += 1
                first_seen.setdefault(phrase, position)

    order = lambda kw: (-(unigrams[kw] or bigrams[kw]), first_seen[kw])  # noqa: E731
    phrases = sorted((p for p, c in bigrams.items() if c >= 2), key=order)[: limit // 3]
    in_phrases = {w for p in phrases for w in p.split()}
    words = sorted((w for w in unigrams if w not in in_phrases), key=order)
    return (phrases + words)[:limit]


def _variants(keyword: str) -> list[str]:
    variants = {keyword}
    if keyword.endswith("s") and len(keyword) > 3:
        variants.add(keyword[:-1])
    else:
        variants.add(keyword + "s")
    return sorted(variants, key=len, reverse=True)


def contains_keyword(text_lower: str, keyword: str) -> bool:
    for variant in _variants(keyword):
        pattern = r"(?<![a-z0-9])" + re.escape(variant).replace(r"\ ", r"[\s-]+") + r"(?![a-z0-9+#])"
        if re.search(pattern, text_lower):
            return True
    return False


def match_keywords(resume_text: str, job_description: str, limit: int = 30) -> KeywordMatch:
    keywords = extract_keywords(job_description, limit)
    lower = resume_text.lower()
    matched = [k for k in keywords if contains_keyword(lower, k)]
    missing = [k for k in keywords if k not in matched]
    return KeywordMatch(keywords=keywords, matched=matched, missing=missing)
