from __future__ import annotations

from pathlib import Path
import fitz  # PyMuPDF

def extract_text_by_page(source: str | Path | bytes) -> list[str]:
    if isinstance(source, bytes):
        doc = fitz.open(stream=source, filetype="pdf")
    else:
        doc = fitz.open(str(source))
    return [page.get_text("text") for page in doc]


def extract_text(source: str | Path | bytes) -> str:
    return "\n".join(extract_text_by_page(source))
