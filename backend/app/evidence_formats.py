from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from email import policy
from email.errors import MessageError
from email.parser import BytesParser
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import pymupdf
from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from lxml.etree import XMLSyntaxError
from PIL import Image

PDF = "application/pdf"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
EML = "message/rfc822"
TEXT = "text/plain"
IMAGE_TYPES = {
    ".png": ("PNG", "image/png"),
    ".jpg": ("JPEG", "image/jpeg"),
    ".jpeg": ("JPEG", "image/jpeg"),
    ".webp": ("WEBP", "image/webp"),
    ".tif": ("TIFF", "image/tiff"),
    ".tiff": ("TIFF", "image/tiff"),
}

MAX_IMAGE_PIXELS = 25_000_000
MAX_PAGES = 200
MAX_DOCX_EXPANDED_BYTES = 60 * 1024 * 1024
MAX_PREVIEW_CHARACTERS = 50_000
MAX_PREVIEW_SIDE = 1400

pymupdf.TOOLS.mupdf_display_errors(False)
pymupdf.TOOLS.mupdf_display_warnings(False)
pdf_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pdf")


class InvalidEvidence(ValueError):
    """The requested document format could not be validated."""


PARSER_ERRORS = (
    BadZipFile,
    Image.DecompressionBombError,
    KeyError,
    MessageError,
    PackageNotFoundError,
    RuntimeError,
    SyntaxError,
    ValueError,
    XMLSyntaxError,
)


@dataclass(frozen=True)
class FileFormat:
    mime_type: str
    pages: int = 1


def read_plain_text(path: Path) -> str:
    data = path.read_bytes()
    encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    content = data.decode(encoding)
    if not content.strip() or any(ord(char) < 32 and char not in "\t\n\r\f" for char in content):
        raise InvalidEvidence("Upload a nonempty UTF-8 text file or a UTF-16 file with a byte-order mark.")
    return content


class EmailHTMLText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.ignored = 0

    def handle_starttag(self, tag, _attrs):
        if tag in {"script", "style", "head"}:
            self.ignored += 1
        if not self.ignored and tag in {"br", "div", "p", "li", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "head"} and self.ignored:
            self.ignored -= 1

    def handle_data(self, data):
        if not self.ignored:
            self.parts.append(data)


def read_email(path: Path) -> str:
    raw = path.read_bytes()
    if b"\n\n" not in raw.replace(b"\r\n", b"\n"):
        raise InvalidEvidence("Upload an EML message with headers and a body separator.")
    message = BytesParser(policy=policy.default).parsebytes(raw)
    headers = ("From", "To", "Date", "Subject", "Message-ID")
    if message.defects or sum(bool(message.get(header)) for header in headers) < 2:
        raise InvalidEvidence("The EML message headers could not be read.")
    lines = [f"{header}: {message[header]}" for header in headers if message.get(header)]
    body = message.get_body(preferencelist=("plain", "html"))
    if body is None:
        return "\n".join(lines)
    body_text = body.get_content()
    if not isinstance(body_text, str):
        raise InvalidEvidence("The EML message body could not be read.")
    if body.get_content_subtype() == "html":
        parser = EmailHTMLText()
        parser.feed(body_text)
        parser.close()
        body_text = "".join(parser.parts).strip()
    return "\n".join([*lines, "", body_text])


def read_docx(path: Path) -> str:
    with ZipFile(path) as archive:
        items = archive.infolist()
        if (
            len(items) > 3000
            or sum(info.file_size for info in items) > MAX_DOCX_EXPANDED_BYTES
            or any(info.flag_bits & 1 for info in items)
        ):
            raise InvalidEvidence("The DOCX archive exceeds the processing limit or is encrypted.")
        files = archive.namelist()
        if (
            len(set(files)) != len(files)
            or not {"[Content_Types].xml", "word/document.xml"}.issubset(files)
            or any(name.lower().endswith("vbaproject.bin") for name in files)
        ):
            raise InvalidEvidence("Upload a standard DOCX document without macros.")
    document = Document(path)
    parts = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(parts).strip()


def check_image_size(image: Image.Image) -> None:
    if image.width * image.height > MAX_IMAGE_PIXELS:
        raise InvalidEvidence("Image exceeds the 25 megapixel processing limit.")


def inspect_pdf(path: Path) -> FileFormat:
    with path.open("rb") as stream:
        if not stream.read(8).startswith(b"%PDF-"):
            raise InvalidEvidence("The file does not have a PDF header.")
    with pymupdf.open(path, filetype="pdf") as document:
        if document.needs_pass or not 1 <= document.page_count <= MAX_PAGES:
            raise InvalidEvidence("Upload an unlocked PDF with 1 to 200 pages.")
        document.load_page(0)
        return FileFormat(PDF, document.page_count)


def inspect_evidence(path: Path, suffix: str) -> FileFormat:
    try:
        if suffix == ".pdf":
            return pdf_executor.submit(inspect_pdf, path).result()
        if suffix in IMAGE_TYPES:
            expected, mime_type = IMAGE_TYPES[suffix]
            with Image.open(path, formats=[expected]) as image:
                check_image_size(image)
                pages = image.n_frames if expected == "TIFF" else 1
                if pages > MAX_PAGES:
                    raise InvalidEvidence("Upload an image with no more than 200 pages.")
                image.verify()
            with Image.open(path, formats=[expected]) as image:
                image.load()
            return FileFormat(mime_type, pages)
        if suffix == ".docx":
            read_docx(path)
            return FileFormat(DOCX)
        if suffix == ".eml":
            read_email(path)
            return FileFormat(EML)
        if suffix == ".txt":
            read_plain_text(path)
            return FileFormat(TEXT)
    except InvalidEvidence:
        raise
    except (*PARSER_ERRORS, OSError) as error:
        raise InvalidEvidence("The file is unreadable or its contents do not match the filename.") from error
    raise InvalidEvidence("Choose a PDF, PNG, JPEG, WebP, TIFF, EML, TXT or DOCX file.")


def render_pdf(path: Path, page: int, max_side: int = MAX_PREVIEW_SIDE, zoom: float = 2) -> bytes:
    with pymupdf.open(path, filetype="pdf") as document:
        pdf_page = document.load_page(page - 1)
        scale = min(zoom, max_side / max(pdf_page.rect.width, pdf_page.rect.height, 1))
        pixels = pdf_page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB)
        return pixels.tobytes("png")


def render_preview(path: Path, mime_type: str, page: int) -> tuple[bytes, str]:
    if mime_type == PDF:
        return pdf_executor.submit(render_pdf, path, page).result(), "image/png"
    if mime_type.startswith("image/"):
        with Image.open(path) as image:
            image.seek(page - 1)
            check_image_size(image)
            image.thumbnail((MAX_PREVIEW_SIDE, MAX_PREVIEW_SIDE))
            pixels = BytesIO()
            image.convert("RGB").save(pixels, "PNG")
            return pixels.getvalue(), "image/png"
    text = {TEXT: read_plain_text, EML: read_email, DOCX: read_docx}[mime_type](path)
    if not text.strip():
        text = "This document has no text preview."
    if len(text) > MAX_PREVIEW_CHARACTERS:
        text = text[:MAX_PREVIEW_CHARACTERS] + "\n\n[Preview limited to the first 50,000 characters.]"
    return text.encode(), TEXT
