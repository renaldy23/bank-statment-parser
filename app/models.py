from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Literal

Direction = Literal["IN", "OUT", "UNKNOWN"]


@dataclass
class ParsedTransaction:
    sourceBank: str
    accountNumber: str | None
    pocketName: str | None
    date: str
    time: str | None
    description: str
    reference: str | None
    direction: Direction
    amount: float
    balanceAfter: float | None
    rawText: str
    confidence: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ParseResult:
    bank: str
    accountNumber: str | None
    pocketName: str | None
    period: dict[str, str | None]
    transactions: list[ParsedTransaction]
    rawTextPreview: str

    def to_dict(self) -> dict:
        return {
            "bank": self.bank,
            "accountNumber": self.accountNumber,
            "pocketName": self.pocketName,
            "period": self.period,
            "transactions": [t.to_dict() for t in self.transactions],
            "rawTextPreview": self.rawTextPreview,
        }
