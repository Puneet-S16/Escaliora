import pytest

from app.extraction import PageReading
from app.identifier_review import review_identifiers
from app.inference import Analysis, Fact


def review(field, value, text, original=None, filename="receipt.pdf"):
    result = Analysis(
        category="other",
        fields={field: Fact(value=value, quote=value, source="p1", confidence=1)},
        missing_evidence=[],
        summaries={"p1": "Receipt"},
    )
    issues = review_identifiers(result, {"p1": PageReading(text, original)}, {filename})
    return result.fields[field], issues


@pytest.mark.parametrize(
    "text",
    [
        "Order number: REF-123",
        "Duplicate case record for REF-123",
        "Complaint ID: REF-123",
        "Example seller complaint reference: REF-123",
        "NCH complaint reference: REF-123",
        "The merchant did not issue complaint reference: REF-123",
    ],
)
def test_reference_requires_affirmative_seller_attribution(text):
    assert review("company_reference", "REF-123", text)[0] is None


@pytest.mark.parametrize(
    "value,filename",
    [
        ("ticket.pdf", "ticket.pdf"),
        ("TKT-223", "TKT-223.eml"),
        ("fixture-919", "receipt.pdf"),
    ],
)
def test_artifact_identifiers_are_withheld(value, filename):
    assert (
        review("company_reference", value, "Seller complaint reference: " + value, filename=filename)[0] is None
    )


def test_issuer_provenance_and_supported_reference_spacing():
    processed = "The merchant assigned a complaint number: SR-12 348"
    original = processed.replace("12 348", "12348")
    fact, issues = review("company_reference", "SR-12 348", processed, original)
    assert not issues and fact.value == "SR-12348" and fact.quote == processed
    assert review("company_reference", "SR-12348", original, processed)[1] == {}
    fact, issues = review("company_reference", "SR-12 348", processed)
    assert not issues and fact.value == "SR-12 348"


def test_contact_spacing_and_character_ambiguity():
    fact, issues = review("seller_contact", "ada @example.org", "ada @example.org", "ada@example.org")
    assert not issues and fact.value == "ada@example.org" and fact.quote == "ada @example.org"
    for raw, second in [("ada0@example.org", "adaO@example.org"), ("adaO7@example.org", "adaO7@example.org")]:
        fact, issues = review("seller_contact", second, second, raw)
        assert "seller_contact" in issues and fact.value == second
    fact, issues = review("order_reference", "BOOK 377", "BOOK 377", "BOOK 377")
    assert "order_reference" in issues and fact.value == "BOOK 377"


def test_scan_preprocessing_keeps_raw_page_and_runs_identifier_pass(tmp_path, monkeypatch):
    from io import BytesIO

    from PIL import Image, ImageDraw

    from app import extraction

    path = tmp_path / "receipt.png"
    page = Image.new("RGB", (300, 90), "#dfdfdf")
    ImageDraw.Draw(page).text((12, 16), "Email: alpha@example.org", fill="#656565")
    page.save(path)
    calls = []

    def recognize(pixels, options):
        with Image.open(BytesIO(pixels)) as image:
            calls.append((image.getextrema(), options))
        return "RAW: alpha @example.org\n" if not options else "Email: alpha@example.org\n"

    monkeypatch.setattr(extraction, "recognize", recognize)
    reading = extraction.read_page(path, "image/png", 1)
    assert reading.original_ocr == "RAW: alpha @example.org\n"
    assert reading.text == "Email: alpha@example.org\n"
    assert calls[0][0] != calls[1][0] and calls[0][1] == []
    assert "--psm" in calls[1][1] and "load_system_dawg=0" in calls[1][1]
