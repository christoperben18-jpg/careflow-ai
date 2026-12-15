"""Illustrative synthetic benefits workflow, separate from clinical approvals."""

import json
import re
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import engine
from app.routes import S, patient

router = APIRouter()
labels = {
    "allowed": "Allowed treatment cost",
    "deductible": "Annual deductible",
    "met": "Deductible already met",
    "coinsurance": "Coinsurance",
    "oop": "Remaining out-of-pocket maximum",
}
money = Decimal("0.01")


class Values(BaseModel):
    allowed: Decimal = Field(ge=0, le=10000000, max_digits=12, decimal_places=2)
    deductible: Decimal = Field(ge=0, le=10000000, max_digits=12, decimal_places=2)
    met: Decimal = Field(ge=0, le=10000000, max_digits=12, decimal_places=2)
    coinsurance: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)
    oop: Decimal = Field(ge=0, le=10000000, max_digits=12, decimal_places=2)


class Review(BaseModel):
    expected_version: int = Field(ge=0)
    values: Values


def estimate(v: Values):
    if v.met > v.deductible:
        raise HTTPException(422, "Deductible met exceeds annual deductible")
    applied = min(v.allowed, v.deductible - v.met)
    co = ((v.allowed - applied) * v.coinsurance / 100).quantize(
        money, rounding=ROUND_HALF_UP
    )
    responsibility = min(v.oop, applied + co).quantize(money)
    return {
        "applied_deductible": applied,
        "coinsurance_before_cap": co,
        "patient": responsibility,
        "insurer": v.allowed - responsibility,
    }


def source(db, s, p, d):
    person = s.item(db, patient + " AND id=:p", p=p)
    row = s.item(
        db,
        "SELECT id,filename,status FROM documents WHERE tenant_id=:t AND patient_id=:p AND id=:d",
        p=p,
        d=d,
    )
    pages = s.q(
        db,
        "SELECT page_number,content FROM document_pages WHERE tenant_id=:t AND document_id=:d ORDER BY page_number",
        d=d,
    ).all()
    if not pages:
        raise HTTPException(409, "Document processing is not complete")
    identifiers = [
        match.group(1)
        for page in pages
        for match in re.finditer(
            r"^Patient:\s*([A-Z0-9-]{3,32})\s*$",
            page.content,
            flags=re.MULTILINE,
        )
    ]
    if identifiers != [person.external_id]:
        raise HTTPException(
            422, "Statement patient identifier does not match the selected patient"
        )
    found = {}
    for page in pages:
        for line in page.content.splitlines():
            for key, label in labels.items():
                pattern = rf"^{re.escape(label)}\s*:\s*\$?([0-9]+(?:\.[0-9]{{1,2}})?)(?:\s*%|\s*USD)?\s*$"
                match = re.fullmatch(pattern, line.strip(), flags=re.IGNORECASE)
                if match:
                    if key in found:
                        raise HTTPException(422, f"Duplicate {label} in document")
                    found[key] = {
                        "value": match.group(1),
                        "page": page.page_number,
                        "quote": line.strip(),
                    }
    if len(found) != len(labels):
        raise HTTPException(
            422, "Document lacks a complete supported benefits statement"
        )
    return row, found


@router.get("/patients/{p}/benefits/{d}")
def detail(p: UUID, d: UUID, s: S):
    with engine.begin() as db:
        document, citations = source(db, s, p, d)
        reviewed = s.q(
            db,
            """SELECT b.values_json,b.source_json,b.version,b.reviewer_id,b.updated_at,u.email reviewer
            FROM benefit_reviews b
            JOIN memberships m ON (m.tenant_id,m.id)=(b.tenant_id,b.reviewer_id)
            JOIN users u ON u.id=m.user_id
            WHERE b.tenant_id=:t AND b.patient_id=:p AND b.document_id=:d""",
            p=p,
            d=d,
        ).first()
        values = Values.model_validate(
            reviewed.values_json
            if reviewed
            else {key: item["value"] for key, item in citations.items()}
        )
        s.log(db, "Viewed benefits", p, d)
        return {
            "document": document.filename,
            "document_id": d,
            "status": "reviewed" if reviewed else "draft",
            "version": reviewed.version if reviewed else 0,
            "values": values,
            "citations": reviewed.source_json if reviewed else citations,
            "estimate": estimate(values) if reviewed else None,
            "reviewer_id": reviewed.reviewer_id if reviewed else None,
            "reviewer": reviewed.reviewer if reviewed else None,
            "reviewed_at": reviewed.updated_at if reviewed else None,
            "assumptions": "Illustrative covered, in-network service. Deductible then coinsurance, capped by remaining out-of-pocket amount. No copays, exclusions, multiple services or plan adjudication.",
        }


@router.post("/patients/{p}/benefits/{d}/review")
def review(p: UUID, d: UUID, body: Review, s: S):
    result = estimate(body.values)
    with engine.begin() as db:
        _, citations = source(db, s, p, d)
        current = s.q(
            db,
            "SELECT version FROM benefit_reviews WHERE tenant_id=:t AND patient_id=:p AND document_id=:d FOR UPDATE",
            p=p,
            d=d,
        ).first()
        version = current.version if current else 0
        if version != body.expected_version:
            raise HTTPException(409, "Benefits review changed. Reload first.")
        s.q(
            db,
            """INSERT INTO benefit_reviews(tenant_id,patient_id,document_id,reviewer_id,values_json,source_json)
            VALUES(:t,:p,:d,:actor,CAST(:values AS jsonb),CAST(:source AS jsonb))
            ON CONFLICT(tenant_id,document_id) DO UPDATE SET
            values_json=EXCLUDED.values_json,source_json=EXCLUDED.source_json,
            reviewer_id=EXCLUDED.reviewer_id,version=benefit_reviews.version+1,updated_at=clock_timestamp()""",
            p=p,
            d=d,
            actor=s.actor,
            values=body.values.model_dump_json(),
            source=json.dumps(citations),
        )
        s.q(
            db,
            "UPDATE documents SET status='benefits_reviewed' WHERE tenant_id=:t AND patient_id=:p AND id=:d",
            p=p,
            d=d,
        )
        s.log(db, "Reviewed benefits", p, d)
    return {"status": "reviewed", "version": version + 1, "estimate": result}
