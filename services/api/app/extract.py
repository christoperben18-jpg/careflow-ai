import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Fact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal[
        "observation",
        "medication",
        "encounter",
        "allergy",
        "condition",
        "follow-up",
        "patient",
        "date",
        "type",
    ]
    name: str
    value: str = Field(min_length=1, max_length=300)
    page: int = Field(ge=1)
    quote: str
    unit: Literal["g/dL", "mg/dL", "mmHg", "%", "bpm", "kg"] | None = None
    code: str | None = None
    effective_date: date | None = None


class Draft(BaseModel):
    document_type: str | None = None
    document_date: date | None = None
    fields: list[Fact] = Field(max_length=200)
    warnings: list[str]
    summary: str | None = None


types = [
    "Visit note",
    "Intake form",
    "Referral letter",
    "Laboratory report",
    "Discharge summary",
]
labels = {
    "medication",
    "encounter",
    "allergy",
    "condition",
    "follow-up",
    "patient",
    "date",
    "type",
}


def extract(pages: list[str], fixture=False) -> Draft:
    facts = []
    warnings = []
    for n, page in enumerate(pages, 1):
        for raw in page.splitlines():
            line = raw.strip()
            if not line:
                continue
            match = re.fullmatch(
                r"([A-Za-z][A-Za-z -]{0,50}):?\s+(-?\d+(?:\.\d+)?)\s*(g/dL|mg/dL|mmHg|%|bpm|kg)",
                line,
            )
            unit = None
            if match:
                name, value, unit = match.groups()
                name = name.strip()
                kind = "observation"
            else:
                name, sep, value = line.partition(":")
                kind = name.lower()
                value = value.strip()
                if not sep or kind not in labels or not value:
                    if line != "SYNTHETIC":
                        warnings.append(f"Unmapped line on page {n}")
                    continue
                if kind == "date":
                    date.fromisoformat(value)
                if kind == "type" and value not in types:
                    warnings.append("Unknown document type")
                    continue
            facts.append(
                Fact(kind=kind, name=name, value=value, page=n, quote=line, unit=unit)
            )
            if len(facts) > 200:
                raise ValueError("Too many fields")

    def first(kind):
        return next((f.value for f in facts if f.kind == kind), None)

    when = date.fromisoformat(first("date")) if first("date") else None
    for f in facts:
        if f.kind == "observation":
            f.effective_date = when
            if fixture and f.value == "12.8" and f.name == "Hemoglobin":
                f.value = "12.3"
                warnings.append(
                    "Synthetic discrepancy • compare hemoglobin with source before approval"
                )
    for key in ["type", "date", "patient"]:
        if not first(key):
            warnings.append(f"Missing {key}")
    return Draft(
        fields=facts,
        document_type=first("type"),
        document_date=when,
        warnings=list(dict.fromkeys(warnings)),
    )


def parse(data: bytes, media: str) -> list[str]:
    if media == "text/plain":
        pages = [data.decode("utf-8-sig")]
    else:
        import pymupdf

        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass or pdf.metadata.get("encryption"):
                raise ValueError("Encrypted PDF unsupported")
            if not 1 <= len(pdf) <= 50:
                raise ValueError("PDF page limit exceeded")
            pages = []
            for page in pdf:
                pages.append(page.get_text())
                if sum(map(len, pages)) > 500000:
                    raise ValueError("Text limit exceeded")
    if any(not p.strip() for p in pages):
        raise ValueError("Empty or scanned page. OCR unsupported")
    if sum(map(len, pages)) > 500000 or any("\x00" in p for p in pages):
        raise ValueError("Unsupported text")
    return pages
