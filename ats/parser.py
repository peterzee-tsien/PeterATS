"""PDF text extraction."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import BinaryIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError


class ResumeParseError(Exception):
    """Raised when an uploaded file cannot be read as a resume PDF."""


@dataclass
class ParsedResume:
    text: str
    page_count: int
    links: list[str] = field(default_factory=list)


def _page_links(page) -> list[str]:
    links = []
    try:
        for annot in page.get("/Annots") or []:
            obj = annot.get_object()
            action = obj.get("/A")
            if action is not None:
                uri = action.get_object().get("/URI")
                if uri:
                    links.append(str(uri))
    except Exception:  # Malformed annotations should never break parsing.
        pass
    return links


def read_pdf(stream: BinaryIO) -> ParsedResume:
    """Extract text and hyperlinks from *every* page of a PDF.

    Raises ResumeParseError if the file is not a valid PDF, is encrypted,
    or has no pages.
    """
    try:
        reader = PdfReader(stream)
        if reader.is_encrypted:
            raise ResumeParseError(
                "This PDF is password-protected. Please upload an unlocked copy."
            )
        pages = reader.pages
        if len(pages) == 0:
            raise ResumeParseError("This PDF has no pages.")
        text = "\n".join((page.extract_text() or "") for page in pages)
        links = [link for page in pages for link in _page_links(page)]
    except ResumeParseError:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError, OSError) as exc:
        raise ResumeParseError(
            "We couldn't read this file. Make sure it is a valid PDF."
        ) from exc
    return ParsedResume(text=text, page_count=len(pages), links=links)
