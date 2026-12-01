"""Semantic and transcription checks for evidence-linked identifiers."""

import re
from pathlib import Path

from app.extraction import PageReading
from app.inference import mask

# Require an affirmative attribution directly attached to the candidate identifier.
ISSUER = r"(?:seller|merchant|retailer|company|vendor|provider|supplier)"
COMPLAINT = r"(?:complaint|grievance)"
REFERENCE = r"(?:reference(?:\s+(?:number|no\.?|id))?|ref\.?|number|no\.?|id|ticket)"
SELLER_REFERENCE = re.compile(
    rf"(?i)^\s*(?:(?:the\s+)?{ISSUER}(?:'s|’s)?\s+{COMPLAINT}\s+{REFERENCE}"
    rf"|{COMPLAINT}\s+{REFERENCE}\s+(?:issued|assigned|provided)\s+by\s+(?:the\s+)?{ISSUER}"
    rf"|(?:the\s+)?{ISSUER}\s+(?:assigned|issued|provided)\s+(?:me\s+)?(?:a\s+|the\s+)?{COMPLAINT}\s+{REFERENCE}"
    rf"|(?:the\s+)?{ISSUER}\s+(?:registered|logged|acknowledged)\s+(?:my|our|your|the)\s+{COMPLAINT}\s+(?:under|with)\s+(?:the\s+)?{REFERENCE})"
    r"(?:\s+(?:is|was))?\s*[:#=–-]?\s*$"
)
EMAIL = re.compile(r"[A-Za-z0-9_%+'-]+(?:\.[A-Za-z0-9_%+'-]+)*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
REFERENCE_WITH_SPACES = re.compile(r"[A-Za-z]{1,12}-\d+(?:[ \t]+\d+)+")
TOKEN_EDGE = r"[\w@.+-]"


def seller_reference_quote(text: str, value: str) -> str | None:
    if re.fullmatch(r"(?:synthetic|fixture)[-_][\w-]+", value, re.I) or re.search(
        r"\.(?:pdf|docx?|png|jpe?g|webp|tiff?|txt|eml)$", value, re.I
    ):
        return None
    # Search the original line even when the model returned a shorter verbatim quote.
    for line in text.splitlines():
        prefix, found, suffix = line.partition(value)
        if found and suffix.strip() in {"", ".", ";"} and SELLER_REFERENCE.fullmatch(prefix):
            return line.strip()
    return None


def corroborated(value: str, original: str) -> bool:
    return bool(re.search(rf"(?<!{TOKEN_EDGE}){re.escape(value)}(?!{TOKEN_EDGE})", original))


def review_identifiers(analysis, pages: dict[str, PageReading], filenames: set[str]) -> dict[str, str]:
    """Retain raw quotes. Return fields that require manual transcription before use."""
    issues = {}
    for name in ("seller_contact", "order_reference", "company_reference"):
        fact = analysis.fields.get(name)
        if not fact:
            continue
        page = pages[fact.source]
        if name == "company_reference":
            # Only quote text already visible to the model after masking.
            quote = seller_reference_quote(mask(page.text), fact.value)
            if (
                not quote
                or len(quote) > 500
                or any(fact.value.casefold() in {f.casefold(), Path(f).stem.casefold()} for f in filenames)
            ):
                analysis.fields[name] = None
                continue
            fact.quote = quote
        if page.original_ocr is None:
            continue
        value = fact.value
        original = page.original_ocr
        if name == "seller_contact" and "@" in value:
            compact = re.sub(r"[ \t]*([@.])[ \t]*", r"\1", value)
            if EMAIL.fullmatch(compact):
                value = compact
                original = re.sub(r"[ \t]*([@.])[ \t]*", r"\1", original)
            else:
                issues[name] = "OCR could not establish a complete email address."
                continue
        elif name.endswith("reference") and REFERENCE_WITH_SPACES.fullmatch(value):
            compact = re.sub(r"[ \t]+", "", value)
            if corroborated(compact, page.original_ocr):
                value = compact
        elif name.endswith("reference") and re.fullmatch(r"[A-Za-z]{1,12}-\d+", value):
            # The processed pass independently observed a compact code. Compare the same
            # prefix and digit sequence in the original, permitting only digit-to-digit spacing.
            prefix, digits = value.split("-")
            pattern = r"[ \t]*".join(digits)
            if re.search(rf"(?<!{TOKEN_EDGE}){prefix}-{pattern}(?!{TOKEN_EDGE})", original):
                original = value

        # A repeated digit/letter ambiguity can survive both page segmentation modes.
        # Never substitute a digit for a letter (or the reverse).
        if (
            not page.enhanced_readable
            or re.search(r"(?:\dO|O\d)", value)
            or not corroborated(value, original)
            or (name.endswith("reference") and any(c.isspace() for c in value))
        ):
            issues[name] = "OCR readings are uncertain. Inspect the original page and type the identifier."
        else:
            fact.value = value
    return issues
