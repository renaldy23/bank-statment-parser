from __future__ import annotations

from pathlib import Path
from app.pdf_text import extract_text
from app.parsers.bca import looks_like_bca, looks_like_bca_csv, parse_bca, parse_bca_csv
from app.parsers.jago import looks_like_jago, parse_jago


def parse_statement(source: str | Path | bytes, bank_hint: str | None = None):
    hint = (bank_hint or "").upper()

    csv_text = _maybe_read_text_statement(source)
    if csv_text is not None:
        if hint == "BCA" or (not hint and looks_like_bca_csv(csv_text)):
            return parse_bca_csv(csv_text)

    text = extract_text(source)
    if hint == "BCA" or (not hint and looks_like_bca(text)):
        return parse_bca(text)
    if hint in {"JAGO", "BANK_JAGO"} or (not hint and looks_like_jago(text)):
        return parse_jago(text)
    raise ValueError("Unsupported/unknown bank statement format")


def _maybe_read_text_statement(source: str | Path | bytes) -> str | None:
    if isinstance(source, bytes):
        if source.startswith(b"%PDF"):
            return None
        for encoding in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                return source.decode(encoding)
            except UnicodeDecodeError:
                continue
        return None

    if isinstance(source, str) and ("Date,Description,Branch,Amount" in source or "Account No.,=," in source):
        return source

    path = Path(source)
    if path.exists() and path.suffix.lower() in {".csv", ".txt"}:
        for encoding in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                return path.read_text(encoding=encoding)
            except UnicodeDecodeError:
                continue

    return None
