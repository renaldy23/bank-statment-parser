from __future__ import annotations

import re
from app.models import ParsedTransaction, ParseResult
from app.parsers.common import normalize_spaces, parse_idr_number
from app.parsers.common import iso_from_jago_date

DATE_RE = re.compile(r"^(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})$")
TIME_RE = re.compile(r"^\d{2}:\d{2}$")
AMOUNT_RE = re.compile(r"^[+-]\d[\d.]*$")


def looks_like_jago(text: str) -> bool:
    return "Pockets Transactions History" in text or "Bank Jago" in text


def parse_jago(text: str) -> ParseResult:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    account_number = None
    pocket_name = None
    for line in lines:
        m = re.match(r"^(.+?)\s+(\d{8,})$", line)
        if m and "Page" not in line:
            pocket_name = m.group(1).strip()
            account_number = m.group(2)
            break

    period_from = period_to = None
    for line in lines:
        m = re.search(r"(\d{1,2}\s+[A-Za-z]+\s+\d{4})\s+-\s+(\d{1,2}\s+[A-Za-z]+\s+\d{4})", line)
        if m:
            period_from = _parse_jago_date_string(m.group(1))
            period_to = _parse_jago_date_string(m.group(2))
            break

    txs: list[ParsedTransaction] = []
    i = 0
    while i < len(lines):
        m = DATE_RE.match(lines[i])
        if not m or i + 1 >= len(lines) or not TIME_RE.match(lines[i + 1]):
            i += 1
            continue

        tx_date = iso_from_jago_date(m.group(1), m.group(2), m.group(3))
        tx_time = lines[i + 1]
        start = i
        i += 2
        body: list[str] = []
        while i < len(lines) and not (DATE_RE.match(lines[i]) and i + 1 < len(lines) and TIME_RE.match(lines[i + 1])):
            if lines[i] == "Disclaimer":
                break
            body.append(lines[i])
            i += 1

        # Last two numeric-looking values are amount and balance.
        amount_idx = None
        for idx, item in enumerate(body):
            if AMOUNT_RE.match(item):
                amount_idx = idx
                break
        if amount_idx is None:
            continue

        amount_raw = body[amount_idx]
        balance_after = None
        if amount_idx + 1 < len(body) and re.match(r"^\d[\d.]*$", body[amount_idx + 1]):
            balance_after = parse_idr_number(body[amount_idx + 1])

        direction = "IN" if amount_raw.startswith("+") else "OUT"
        amount = parse_idr_number(amount_raw)
        detail_lines = body[:amount_idx]
        reference = next((x for x in detail_lines if x.startswith("ID#")), None)
        description = normalize_spaces(" ".join(x for x in detail_lines if not x.startswith("ID#")))
        raw_text = "\n".join(lines[start:i])

        txs.append(ParsedTransaction(
            sourceBank="JAGO",
            accountNumber=account_number,
            pocketName=pocket_name,
            date=tx_date,
            time=tx_time,
            description=description,
            reference=reference,
            direction=direction,
            amount=amount,
            balanceAfter=balance_after,
            rawText=raw_text,
            confidence=0.95,
        ))

    return ParseResult(
        bank="JAGO",
        accountNumber=account_number,
        pocketName=pocket_name,
        period={"from": period_from, "to": period_to},
        transactions=txs,
        rawTextPreview=text[:1000],
    )


def _parse_jago_date_string(value: str) -> str:
    m = DATE_RE.match(value.strip())
    if not m:
        return value
    return iso_from_jago_date(m.group(1), m.group(2), m.group(3))
