from __future__ import annotations

import hashlib
import re
from datetime import date

ID_MONTHS = {
    "JANUARI": 1, "FEBRUARI": 2, "MARET": 3, "APRIL": 4, "MEI": 5, "JUNI": 6,
    "JULI": 7, "AGUSTUS": 8, "SEPTEMBER": 9, "OKTOBER": 10, "NOVEMBER": 11, "DESEMBER": 12,
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MEI": 5, "JUN": 6,
    "JUL": 7, "AGU": 8, "SEP": 9, "OKT": 10, "NOV": 11, "DES": 12,
}
EN_MONTHS = {
    "JANUARY": 1, "FEBRUARY": 2, "MARCH": 3, "APRIL": 4, "MAY": 5, "JUNE": 6,
    "JULY": 7, "AUGUST": 8, "SEPTEMBER": 9, "OCTOBER": 10, "NOVEMBER": 11, "DECEMBER": 12,
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}


def parse_idr_number(value: str) -> float:
    """Parse Indonesian bank numbers: 1,234.56 or 800.000.

    BCA uses comma thousands + dot decimals. Jago examples use dot thousands no decimals.
    """
    s = value.strip().replace("+", "").replace("-", "")
    if "," in s and "." in s:
        return float(s.replace(",", ""))
    if "." in s and "," not in s:
        parts = s.split(".")
        if len(parts[-1]) == 3 and all(p.isdigit() for p in parts):
            return float("".join(parts))
        return float(s)
    return float(s.replace(",", ""))


def normalize_spaces(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def make_import_hash(*parts: object) -> str:
    raw = "|".join(str(p or "") for p in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def iso_from_bca_date(ddmm: str, year: int) -> str:
    day, month = [int(x) for x in ddmm.split("/")]
    return date(year, month, day).isoformat()


def iso_from_jago_date(day: str, month_name: str, year: str) -> str:
    month = EN_MONTHS[month_name.upper()]
    return date(int(year), month, int(day)).isoformat()
