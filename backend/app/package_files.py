"""Create private, reviewable filing copies from the selected evidence."""

import hashlib
from decimal import Decimal
from html import escape
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pymupdf
import reportlab
from PIL import Image, ImageOps
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate

from app.evidence_formats import DOCX, EML, PDF, TEXT, pdf_executor, read_docx, read_email, read_plain_text
from app.nch import RULES
from app.storage import private_path

FONT = "EscalioraVera"
pdfmetrics.registerFont(TTFont(FONT, str(Path(reportlab.__file__).parent / "fonts" / "Vera.ttf")))


class PackageInputError(ValueError):
    """Actionable package validation without private source text."""


def text_pdf(title, paragraphs):
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, title=title, invariant=1)
    normal = ParagraphStyle("body", fontName=FONT, fontSize=10, leading=15, spaceAfter=8)
    heading = ParagraphStyle("title", parent=normal, fontSize=17, leading=22, spaceAfter=14)
    story = [Paragraph(escape(title), heading)]
    for paragraph in paragraphs:
        story.extend(Paragraph(escape(line), normal) for line in str(paragraph).splitlines() if line.strip())
    doc.build(story)
    return output.getvalue()


def jpeg_page(image, side, quality):
    image = ImageOps.exif_transpose(image)
    image.thumbnail((side, side))
    layer = image.convert("RGBA")
    opaque = Image.new("RGB", layer.size, "white")
    opaque.paste(layer, mask=layer.getchannel("A"))
    out = BytesIO()
    opaque.save(out, "JPEG", quality=quality, optimize=True)
    return out.getvalue()


def evidence_pdf(row, root, side, quality):
    path = private_path(root, row.storage_key)
    with path.open("rb") as stream:
        actual_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual_hash != row.sha256:
        raise PackageInputError("An evidence file changed. Review the evidence again.")
    if row.mime_type in {TEXT, EML, DOCX}:
        reader = {TEXT: read_plain_text, EML: read_email, DOCX: read_docx}[row.mime_type]
        if row.mime_type == DOCX:
            # Embedded pictures, headers and drawings can carry evidence outside the extracted paragraphs.
            with ZipFile(path) as z:
                if any(
                    k.startswith(("word/media/", "word/header", "word/footer", "word/drawings/"))
                    for k in z.namelist()
                ):
                    raise PackageInputError(
                        "Export this illustrated Word document to PDF and select that evidence copy."
                    )
        if row.mime_type == EML:
            from email import policy
            from email.parser import BytesParser

            if list(BytesParser(policy=policy.default).parsebytes(path.read_bytes()).iter_attachments()):
                raise PackageInputError(
                    "Select a PDF copy of this email and its attachments for visual review."
                )
        return text_pdf(row.name, [reader(path)])
    with pymupdf.open() as doc:

        def append(image, width, height):
            scale = min(595 / width, 842 / height)
            page = doc.new_page(width=width * scale, height=height * scale)
            page.insert_image(page.rect, stream=jpeg_page(image, side, quality))

        if row.mime_type == PDF:
            with pymupdf.open(path, filetype="pdf") as original:
                for page in original:
                    rect = page.rect
                    scale = min(3, side / max(rect.width, rect.height))
                    pix = page.get_pixmap(
                        matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB, alpha=False
                    )
                    append(
                        Image.frombytes("RGB", (pix.width, pix.height), pix.samples), rect.width, rect.height
                    )
        else:
            with Image.open(path) as source:
                for frame in range(row.preview_pages):
                    source.seek(frame)
                    oriented = ImageOps.exif_transpose(source)
                    append(oriented, oriented.width, oriented.height)
        return doc.tobytes(garbage=4, deflate=True)


def merged_files(parts, max_bytes, max_count):
    files = []
    locations = []
    batch = pymupdf.open()
    try:
        for data in parts:
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                for index in range(len(pdf)):
                    batch.insert_pdf(pdf, from_page=index, to_page=index)
                    chunk = batch.tobytes(garbage=4, deflate=True)
                    if len(chunk) <= max_bytes:
                        locations.append((len(files) + 1, len(batch), index + 1))
                        continue
                    if len(batch) == 1 or len(files) + 1 >= max_count:
                        return None
                    batch.delete_page(-1)
                    files.append(batch.tobytes(garbage=4, deflate=True))
                    batch.close()
                    batch = pymupdf.open()
                    batch.insert_pdf(pdf, from_page=index, to_page=index)
                    if len(batch.tobytes(garbage=4, deflate=True)) > max_bytes:
                        return None
                    locations.append((len(files) + 1, 1, index + 1))
        if len(batch):
            files.append(batch.tobytes(garbage=4, deflate=True))
        return files, locations
    finally:
        batch.close()


def build(target, user_email, draft, kit, evidence, root, events):
    files = {}
    if sum(row.preview_pages for row in evidence) > 200 or sum(row.size_bytes for row in evidence) > 80_000_000:
        raise PackageInputError("Select fewer documents per package (up to 200 source pages and 80 MB total).")
    rule = RULES["ejagriti"]
    index = [f"Annexure {i}: {row.name} | SHA-256 {row.sha256}" for i, row in enumerate(evidence, 1)]
    confirmed = {key: draft["confirmed"][key] for key in draft["facts"]}
    paragraphs = [f"{k.replace('_', ' ').title()}: {v}" for k, v in confirmed.items()]
    sources = {source["citation"]: source for source in draft["sources"]}
    for number, citation in enumerate(draft["citations"], 1):
        source = sources[citation]
        meta = source["metadata"]
        paragraphs.append(f"{source['passage']} [{number}] {meta['title']}, {meta['location']} {meta['url']}")
    if not draft["citations"]:
        paragraphs.append("Supporting legal passage not found.")
    filename = "approved-draft.pdf" if target == "nch" else "04-complaint.pdf"
    files[filename] = text_pdf("Complaint draft", paragraphs + [draft["remedy"]])
    if target == "nch":
        files["handoff-checklist.txt"] = (
            b"Review grievance.txt and the approved draft. Match each option to your current NCH chat.\n"
            b"Check the evidence index and open each PDF under attachments/.\n"
            b"Submit manually and record the docket issued by NCH."
        )
        files["grievance.txt"] = "\n".join(
            f"{k.replace('_', ' ').title()}: {v}" for k, v in kit.items()
        ).encode()
        files["evidence-index.txt"] = "\n".join(index).encode()
        for side, quality in [(2400, 85), (1800, 75), (1400, 65)]:
            parts = (evidence_pdf(row, root, side, quality) for row in evidence)
            merged = merged_files(parts, RULES["nch"]["max_file_bytes"], RULES["nch"]["max_files"])
            if merged is not None:
                chunks, locations = merged
                numbered = []
                annexure = 0
                for part, page, original in locations:
                    if original == 1:
                        annexure += 1
                        numbered.append(index[annexure - 1])
                    numbered.append(f"  Source page {original}: evidence-{part}.pdf, page {page}")
                files["evidence-index.txt"] = "\n".join(numbered).encode()
                files.update({f"attachments/evidence-{i}.pdf": data for i, data in enumerate(chunks, 1)})
                break
        else:
            raise PackageInputError(
                "Selected evidence exceeds the WhatsApp limits. Choose fewer documents and retry."
            )
    else:
        files["01-index.pdf"] = text_pdf("Index", index or ["No annexures selected."])
        chronology = [
            (confirmed.get(key), label)
            for key, label in [("purchase_date", "Purchase"), ("complaint_date", "Complaint recorded")]
        ]
        chronology.extend(events)
        files["02-chronology.pdf"] = text_pdf(
            "Synopsis and chronology",
            [
                f"{date or 'Missing date'} - {label}"
                for date, label in sorted(chronology, key=lambda pair: pair[0] or "9999")
            ]
            + [confirmed.get("description", "Account of events missing.")],
        )
        files["03-parties.pdf"] = text_pdf(
            "Memo of parties",
            [
                f"Complainant contact: {user_email}",
                "Complainant name and address: complete before filing.",
                f"Opposite party: {confirmed.get('company', 'Missing')}",
                "Opposite party address: complete before filing.",
            ],
        )
        files["05-affidavit-placeholder.pdf"] = text_pdf(
            "Affidavit placeholder",
            [
                "Prepare, sign and have the appropriate affidavit notarised before filing. This placeholder is incomplete."
            ],
        )
        checklist = [
            "Complete the filing proforma and missing party details.",
            *rule["upload_fields"],
            *rule["additional_fields"],
            rule["limitation"],
            rule["limitation_source"]["url"],
            "Check the applicable fee and commission on the portal before filing.",
            rule["guide"]["url"],
        ]
        if "amount_paid" in confirmed:
            value = Decimal(confirmed["amount_paid"])
            fee = next(
                cost
                for upper, cost in rule["fee_bands_upper_inr_inclusive_and_fee_inr"]
                if upper is None or value <= upper
            )
            commission = next(
                name
                for name, upper in rule["commission_upper_inr_inclusive"].items()
                if upper is None or value <= upper
            )
            checklist += [
                f"Consideration paid: INR {value}. Pecuniary band: {commission} Commission. Fee band: INR {fee}.",
                rule["jurisdiction_source"]["url"],
                rule["fee_source"]["url"],
            ]
        files["06-checklist.pdf"] = text_pdf("Filing checklist", checklist)
        for i, row in enumerate(evidence, 1):
            files[f"annexures/annexure-{i}.pdf"] = evidence_pdf(row, root, 2200, 82)
        if any(len(data) > rule["displayed_max_file_bytes"] for data in files.values()):
            raise PackageInputError(
                "A filing PDF exceeds the guide's limit. Select a smaller document and retry."
            )
    out = BytesIO()
    with ZipFile(out, "w", ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return out.getvalue()


def package_bytes(*args):
    return pdf_executor.submit(build, *args).result()
