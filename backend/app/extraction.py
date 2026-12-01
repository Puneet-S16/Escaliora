"""Local text extraction. One result corresponds to one page of private evidence."""

import os
import subprocess
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

import pymupdf
from PIL import Image, ImageFilter, ImageOps

from app.evidence_formats import (
    DOCX,
    EML,
    PDF,
    TEXT,
    InvalidEvidence,
    check_image_size,
    pdf_executor,
    read_docx,
    read_email,
    read_plain_text,
    render_pdf,
)


class OCRUnavailable(Exception):
    pass


def pdf_text(path: Path, page: int) -> str:
    with pymupdf.open(path, filetype="pdf") as document:
        return document.load_page(page - 1).get_text(sort=True).strip()


@dataclass(frozen=True)
class PageReading:
    text: str
    original_ocr: str | None = None
    enhanced_readable: bool = True

    @property
    def method(self):
        return "text" if self.original_ocr is None else "ocr"


def read_page(path: Path, mime_type: str, page: int) -> PageReading:
    readers = {DOCX: read_docx, TEXT: read_plain_text, EML: read_email}
    if mime_type in readers:
        return PageReading(readers[mime_type](path))
    if mime_type == PDF:
        text = pdf_executor.submit(pdf_text, path, page).result()
        if text:
            return PageReading(text)
        pixels = pdf_executor.submit(render_pdf, path, page, 3500, 300 / 72).result()
    else:
        with Image.open(path) as image:
            image.seek(page - 1)
            check_image_size(image)
            gray = ImageOps.grayscale(image)
            scale = min(2, 3500 / max(gray.size))
            scaled = gray.resize(tuple(max(1, round(n * scale)) for n in gray.size), Image.Resampling.LANCZOS)
            encoded = BytesIO()
            scaled.save(encoded, "PNG")
            pixels = encoded.getvalue()
    original = recognize(pixels, [])
    with Image.open(BytesIO(pixels)) as image:
        normalized = ImageOps.autocontrast(ImageOps.grayscale(image), cutoff=1)
        sharpened = normalized.filter(ImageFilter.UnsharpMask(radius=1.2, percent=130, threshold=3))
        encoded = BytesIO()
        sharpened.save(encoded, "PNG")
    # Sparse text segmentation and disabled word dictionaries suit identifier-heavy lines.
    candidate = recognize(
        encoded.getvalue(),
        ["--psm", "11", "--dpi", "300", "-c", "load_system_dawg=0", "-c", "load_freq_dawg=0"],
    )
    if not (candidate.strip() or original.strip()):
        raise InvalidEvidence("No readable text found on this page.")
    return PageReading(candidate if candidate.strip() else original, original, bool(candidate.strip()))


def recognize(pixels: bytes, options: list[str]) -> str:
    try:
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", os.getenv("LOCAL_OCR_LANGUAGE", "eng"), *options],
            input=pixels,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=30,
        )
    except (FileNotFoundError, subprocess.SubprocessError) as error:
        raise OCRUnavailable from error
    return result.stdout.decode("utf-8")


def extract_page(path: Path, mime_type: str, page: int) -> tuple[str, str]:
    reading = read_page(path, mime_type, page)
    return reading.text, reading.method
