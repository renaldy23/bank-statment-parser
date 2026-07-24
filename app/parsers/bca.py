from __future__ import annotations

import csv
import re
from datetime import date
from io import StringIO
from app.models import ParsedTransaction, ParseResult
from app.parsers.common import ID_MONTHS, iso_from_bca_date, normalize_spaces, parse_idr_number

DATE_RE = re.compile(r"^\d{2}/\d{2}$")
AMOUNT_RE = re.compile(r"\d{1,3}(?:,\d{3})+\.\d{2}|\d+\.\d{2}")

HEADER_MARKERS = {
    "REKENING TAHAPAN", "KCP ASTANA ANYAR", "TANGGAL", "KETERANGAN", "CBG", "MUTASI", "SALDO",
    "CATATAN:", "MATA UANG", "HALAMAN", "PERIODE", "NO. REKENING", "INDONESIA",
}


def looks_like_bca(text: str) -> bool:
    return "REKENING TAHAPAN" in text and "TANGGAL" in text and "MUTASI" in text


def looks_like_bca_csv(text: str) -> bool:
    normalized = text.replace("\ufeff", "")
    return (
        "Account No.,=," in normalized
        and "Date,Description,Branch,Amount" in normalized
        and "Ending Balance,=," in normalized
    )


def parse_bca_csv(text: str) -> ParseResult:
    """Parse KlikBCA CSV account mutation export.

    KlikBCA exports a small metadata section, then a transaction table with a blank
    header for CR/DB direction, then summary rows. Values often have a leading
    apostrophe so spreadsheet apps keep the original formatting; strip it here.
    """
    rows = list(csv.reader(StringIO(text.replace("\ufeff", ""))))
    account_number: str | None = None
    currency: str | None = None
    tx_header_index: int | None = None

    for i, row in enumerate(rows):
        cells = [_clean_csv_cell(c) for c in row]
        if len(cells) >= 3 and cells[0] == "Account No.":
            account_number = cells[2]
        elif len(cells) >= 3 and cells[0] == "Currency":
            currency = cells[2]
        elif len(cells) >= 6 and cells[0] == "Date" and cells[1] == "Description":
            tx_header_index = i
            break

    txs: list[ParsedTransaction] = []
    first_date: str | None = None
    last_date: str | None = None

    if tx_header_index is not None:
        sequence = 0
        for row in rows[tx_header_index + 1:]:
            cells = [_clean_csv_cell(c) for c in row]
            if not cells or not cells[0]:
                continue
            if cells[0] in {"Starting Balance", "Credit", "Debet", "Debit", "Ending Balance"}:
                break
            if len(cells) < 6:
                continue

            parsed_date = _iso_from_bca_csv_date(cells[0])
            if parsed_date is None:
                continue

            direction_code = cells[4].upper()
            if direction_code == "CR":
                direction = "IN"
            elif direction_code in {"DB", "DR"}:
                direction = "OUT"
            else:
                direction = "UNKNOWN"

            amount = parse_idr_number(cells[3])
            balance_after = parse_idr_number(cells[5]) if cells[5] else None
            description = normalize_spaces(cells[1])[:500]
            if "PINDAHKAN POKET" in description.upper():
                continue
            reference = _extract_bca_reference(description)
            raw_text = ",".join(row)
            sequence += 1

            first_date = first_date or parsed_date
            last_date = parsed_date
            txs.append(
                ParsedTransaction(
                    sourceBank="BCA",
                    accountNumber=account_number,
                    pocketName=None,
                    date=parsed_date,
                    time=None,
                    description=description,
                    reference=reference,
                    direction=direction,
                    amount=amount,
                    balanceAfter=balance_after,
                    rawText=raw_text,
                    confidence=0.99 if direction != "UNKNOWN" else 0.8,
                )
            )

    return ParseResult(
        bank="BCA",
        accountNumber=account_number,
        pocketName=None,
        period={"from": first_date, "to": last_date},
        transactions=txs,
        rawTextPreview=text[:1000],
    )


def parse_bca(text: str) -> ParseResult:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    account_number = _find_account_number(lines)
    period_month, period_year = _find_period(lines)
    year = period_year or 2026

    tx_blocks: list[list[str]] = []
    current: list[str] | None = None
    for line in lines:
        if DATE_RE.match(line):
            if current:
                tx_blocks.append(current)
            current = [line]
            continue
        if current is not None:
            if line.startswith("Bersambung") or line == "Mutasi CR" or line == "Mutasi DB":
                continue
            # Drop obvious repeated headers/noise.
            if line in HEADER_MARKERS or re.match(r"^\d+\s*/\s*\d+$", line):
                continue
            current.append(line)
    if current:
        tx_blocks.append(current)

    txs: list[ParsedTransaction] = []
    sequence = 0
    for block in tx_blocks:
        if len(block) < 2:
            continue
        if any("SALDO AWAL" in x for x in block):
            continue
        # Skip internal transfers between pockets
        if any("PINDAHKAN POKET" in x.upper() for x in block):
            continue
        sequence += 1
        parsed = _parse_bca_block(block, account_number, year, sequence)
        if parsed:
            txs.append(parsed)

    return ParseResult(
        bank="BCA",
        accountNumber=account_number,
        pocketName=None,
        period={
            "from": f"{year}-{period_month:02d}-01" if period_month else None,
            "to": None,
        },
        transactions=txs,
        rawTextPreview=text[:1000],
    )


def _find_account_number(lines: list[str]) -> str | None:
    for i, line in enumerate(lines):
        if line == "NO. REKENING" and i + 2 < len(lines):
            return lines[i + 2] if lines[i + 1] == ":" else lines[i + 1]
    m = re.search(r"NO\. REKENING\s*:?\s*(\d+)", " ".join(lines))
    return m.group(1) if m else None


def _find_period(lines: list[str]) -> tuple[int | None, int | None]:
    joined = " ".join(lines)
    m = re.search(r"PERIODE\s*:?\s*([A-Z]+)\s+(\d{4})", joined)
    if m:
        return ID_MONTHS.get(m.group(1).upper()), int(m.group(2))
    for i, line in enumerate(lines):
        if line == "PERIODE" and i + 3 < len(lines):
            # Usually: PERIODE : APRIL 2026
            candidate = " ".join(lines[i:i+4])
            m = re.search(r"([A-Z]+)\s+(\d{4})", candidate)
            if m:
                return ID_MONTHS.get(m.group(1).upper()), int(m.group(2))
    return None, None


def _parse_bca_block(block: list[str], account_number: str | None, year: int, sequence: int) -> ParsedTransaction | None:
    date = iso_from_bca_date(block[0], year)
    raw_text = "\n".join(block)
    joined = normalize_spaces(" ".join(block[1:]))

    direction = "UNKNOWN"
    if re.search(r"\bDB\b", raw_text) or "TRANSAKSI DEBIT" in raw_text or "BIAYA ADM" in raw_text:
        direction = "OUT"
    if re.search(r"\bCR\b", raw_text) and direction == "UNKNOWN":
        direction = "IN"

    amount: float | None = None
    balance_after: float | None = None

    # Most BCA debit rows put the transaction amount on a line ending with DB.
    db_line_amounts = []
    for line in block:
        if re.search(r"\bDB\b", line):
            db_line_amounts.extend(AMOUNT_RE.findall(line))
    if db_line_amounts:
        amount = parse_idr_number(db_line_amounts[-1])
    else:
        candidates = AMOUNT_RE.findall(raw_text)
        if not candidates:
            return None
        # Prefer comma-formatted amount because earlier unformatted values often appear inside reference text.
        comma_candidates = [c for c in candidates if "," in c]
        if len(comma_candidates) >= 2:
            amount = parse_idr_number(comma_candidates[-2])
            balance_after = parse_idr_number(comma_candidates[-1])
        elif len(comma_candidates) == 1:
            amount = parse_idr_number(comma_candidates[0])
        else:
            amount = parse_idr_number(candidates[-1])

    # If last comma-formatted number is not the amount and looks like running balance, keep it.
    comma_candidates = [c for c in AMOUNT_RE.findall(raw_text) if "," in c]
    if comma_candidates:
        last_val = parse_idr_number(comma_candidates[-1])
        if amount is not None and abs(last_val - amount) > 0.001:
            # BCA running balance tends to include cents .16 in this sample; this is heuristic only.
            balance_after = last_val

    if amount is None:
        return None

    reference = _extract_bca_reference(joined)

    description = _clean_description(block)
    confidence = 0.86 if direction != "UNKNOWN" else 0.65
    if balance_after is None:
        confidence -= 0.08

    return ParsedTransaction(
        sourceBank="BCA",
        accountNumber=account_number,
        pocketName=None,
        date=date,
        time=None,
        description=description,
        reference=reference,
        direction=direction,
        amount=amount,
        balanceAfter=balance_after,
        rawText=raw_text,
        confidence=round(confidence, 2),
    )


def _clean_csv_cell(value: str) -> str:
    return value.strip().lstrip("'").strip()


def _iso_from_bca_csv_date(value: str) -> str | None:
    m = re.match(r"^(\d{2})/(\d{2})/(\d{4})$", _clean_csv_cell(value))
    if not m:
        return None
    day, month, year = [int(part) for part in m.groups()]
    return date(year, month, day).isoformat()


def _extract_bca_reference(text: str) -> str | None:
    ref_match = re.search(r"\b\d{4}/[A-Z0-9]+/[A-Z0-9]+\b", text)
    return ref_match.group(0) if ref_match else None


def _clean_description(block: list[str]) -> str:
    parts = []
    for line in block[1:]:
        if AMOUNT_RE.fullmatch(line.replace(" DB", "")):
            continue
        if re.search(r"^\d{1,3}(?:,\d{3})+\.\d{2}\s+DB$", line):
            continue
        if re.match(r"^\d+\.\d{2}$", line):
            # often amount echo inside reference; keep if no better? skip for cleaner desc.
            continue
        parts.append(line)
    desc = normalize_spaces(" ".join(parts))
    desc = re.sub(r"\s+DB\b", "", desc)
    return desc[:500]
