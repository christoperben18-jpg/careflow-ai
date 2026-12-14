import hashlib
import hmac
import json
import secrets
from uuid import UUID, uuid5

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, ValidationError

from app.db import engine
from app.fhir_schema import Bundle
from app.routes import S, patient

router = APIRouter()
preview_key = secrets.token_bytes(32)
media = "application/fhir+json"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def validate(value):
    if not isinstance(value, dict):
        raise HTTPException(422, "Expected a FHIR JSON object")
    if value.get("resourceType") == "Patient":
        value = {
            "resourceType": "Bundle",
            "type": "collection",
            "entry": [{"resource": value}],
        }
    try:
        if len(canonical(value).encode()) > 1048576:
            raise HTTPException(413, "Maximum Bundle size is 1 MiB")
        bundle = Bundle.model_validate(value)
    except ValidationError as exc:
        issue = exc.errors(include_input=False)[0]
        where = ".".join(
            str(k) for k in issue["loc"] if isinstance(k, int) or str(k).isalnum()
        )[:80]
        reason = issue["msg"] if issue["type"] == "value_error" else issue["type"]
        raise HTTPException(
            422, f"R4 subset validation failed at {where or 'Bundle'}: {reason}"
        ) from exc
    except (ValueError, RecursionError, OverflowError) as exc:
        raise HTTPException(422, "Invalid FHIR JSON value") from exc
    result = bundle.model_dump(mode="json", by_alias=True, exclude_none=True)
    for e in result["entry"]:
        r = e["resource"]
        e["fullUrl"] = (
            f"https://careflow.example.test/fhir/{r['resourceType']}/{r['id']}"
        )
    return result


def resources(bundle):
    return [e["resource"] for e in bundle["entry"]]


def map_document(row, subject):
    d = row.id
    draft = row.corrected_json
    when = draft.get("document_date")
    out = [
        {
            "resourceType": "DocumentReference",
            "id": str(d),
            "subject": subject,
            "status": "current",
            "date": row.created_at.isoformat(),
            "type": {"text": draft.get("document_type") or "Unclassified document"},
            "content": [
                {"attachment": {"title": row.filename, "contentType": row.media_type}}
            ],
        }
    ]
    fields = draft["fields"]
    encs = [i for i, f in enumerate(fields) if f["kind"] == "encounter"]
    for n, f in enumerate(fields):
        kind = f["kind"]
        if kind not in {
            "observation",
            "encounter",
            "condition",
            "allergy",
            "medication",
        }:
            continue
        item = {"id": str(uuid5(d, str(n))), "subject": subject}
        if len(encs) == 1 and kind in {"observation", "condition"}:
            item["encounter"] = {"reference": f"Encounter/{uuid5(d, str(encs[0]))}"}
        value = {"text": f["value"]}
        if kind == "encounter":
            item.update(resourceType="Encounter", status="unknown", type=[value])
            item["class"] = {"display": "Class not documented"}
            if when:
                item["period"] = {"start": when}
        elif kind == "observation":
            item.update(
                resourceType="Observation",
                status="unknown",
                code={"text": f["name"]},
                valueQuantity={"value": float(f["value"]), "unit": f["unit"]},
                derivedFrom=[{"reference": f"DocumentReference/{d}"}],
            )
            if f.get("effective_date"):
                item["effectiveDateTime"] = f["effective_date"]
        elif kind == "medication":
            item.update(
                resourceType="MedicationStatement",
                status="unknown",
                medicationCodeableConcept=value,
            )
        else:
            item.update(
                resourceType="Condition"
                if kind == "condition"
                else "AllergyIntolerance",
                code=value,
            )
            if kind == "allergy":
                item["patient"] = item.pop("subject")
            if when:
                item["recordedDate"] = when
        out.append(item)
    return out


def export_bundle(db, s, p):
    person = s.item(db, patient + " AND id=:p", p=p)
    imported = s.q(
        db,
        "SELECT payload FROM fhir_events WHERE tenant_id=:t AND patient_id=:p AND action='import'",
        p=p,
    ).first()
    if imported:
        items = resources(imported.payload)
    else:
        items = [
            {
                "resourceType": "Patient",
                "id": str(p),
                "identifier": [{"value": person.external_id}],
                "birthDate": person.birth_date.isoformat(),
                "name": [{"family": person.last_name, "given": [person.first_name]}],
            }
        ]
    subject = {
        "reference": "Patient/"
        + next(r["id"] for r in items if r["resourceType"] == "Patient")
    }
    for row in s.q(
        db,
        """SELECT d.id,d.filename,d.media_type,d.created_at,r.corrected_json FROM documents d
        JOIN extraction_runs x ON (x.tenant_id,x.document_id)=(d.tenant_id,d.id)
        JOIN reviews r ON (r.tenant_id,r.extraction_id)=(x.tenant_id,x.id)
        WHERE d.tenant_id=:t AND d.patient_id=:p AND d.status='approved' AND r.decision='approved' ORDER BY d.id""",
        p=p,
    ):
        items.extend(map_document(row, subject))
    return validate(
        {
            "resourceType": "Bundle",
            "type": "collection",
            "entry": [{"resource": r} for r in items],
        }
    )


@router.get(
    "/patients/{p}/fhir",
    response_class=Response,
    responses={200: {"content": {media: {"schema": {"type": "object"}}}}},
)
def export(p: UUID, s: S, resource: str | None = None, download: bool = False):
    with engine.begin() as db:
        bundle = export_bundle(db, s, p)
        obj = (
            bundle
            if not resource
            else next(
                (
                    r
                    for r in resources(bundle)
                    if r["resourceType"] + "/" + r["id"] == resource
                ),
                None,
            )
        )
        if not obj:
            raise HTTPException(404, "Resource not in this patient record")
        kind = obj["resourceType"]
        headers = {"X-Validation": "CareFlow-R4-subset"}
        if download:
            headers["Content-Disposition"] = f'attachment; filename="{kind}.json"'
            s.q(
                db,
                """INSERT INTO fhir_events(tenant_id,patient_id,actor_id,action,resource_type,digest,total)
            VALUES(:t,:p,:actor,'export',:kind,:sha,:n)""",
                p=p,
                actor=s.actor,
                kind=kind,
                sha=fingerprint(obj),
                n=1 if resource else len(resources(bundle)),
            )
        s.log(db, "Exported FHIR" if download else "Viewed FHIR", p)
        return Response(canonical(obj), media_type=media, headers=headers)


class Import(BaseModel):
    resource: dict
    synthetic: bool = Field(strict=True)
    confirm: bool = Field(False, strict=True)
    digest: str | None = Field(None, max_length=64)


@router.post("/fhir/import")
def ingest(body: Import, s: S):
    if not body.synthetic:
        raise HTTPException(422, "Confirm synthetic data")
    bundle = validate(body.resource)
    items = resources(bundle)
    person = next(r for r in items if r["resourceType"] == "Patient")
    mrn = person["identifier"][0]["value"]
    name = person["name"][0]
    sha = hmac.new(
        preview_key, f"{s.t}:{s.actor}:{fingerprint(bundle)}".encode(), hashlib.sha256
    ).hexdigest()
    with engine.begin() as db:
        if s.q(
            db,
            """SELECT id FROM patients WHERE tenant_id=:t AND external_id=:mrn
            UNION ALL SELECT id FROM fhir_events WHERE tenant_id=:t AND source_id=:source""",
            mrn=mrn,
            source=person["id"],
        ).first():
            raise HTTPException(
                409, "Existing patient or source ID. Import cannot overwrite a record."
            )
        preview = {
            "digest": sha,
            "total": len(items),
            "mrn": mrn,
            "bundle": bundle,
            "status": "validated",
        }
        if not body.confirm:
            return preview
        if sha != body.digest:
            raise HTTPException(409, "Preview changed. Validate again.")
        row = s.q(
            db,
            """INSERT INTO patients(tenant_id,external_id,first_name,last_name,birth_date)
            VALUES(:t,:mrn,:first,:last,CAST(:dob AS date)) ON CONFLICT DO NOTHING RETURNING id""",
            mrn=mrn,
            first=name["given"][0],
            last=name["family"],
            dob=person["birthDate"],
        ).first()
        if not row:
            raise HTTPException(409, "Duplicate MRN")
        event = s.q(
            db,
            """INSERT INTO fhir_events(tenant_id,patient_id,actor_id,action,resource_type,digest,total,payload,source_id)
            VALUES(:t,:p,:actor,'import','Bundle',:sha,:n,CAST(:payload AS jsonb),:source)
            ON CONFLICT DO NOTHING RETURNING id""",
            p=row.id,
            actor=s.actor,
            sha=fingerprint(bundle),
            n=len(items),
            payload=canonical(bundle),
            source=person["id"],
        ).first()
        if not event:
            raise HTTPException(409, "Duplicate source")
        s.log(db, "Imported FHIR", row.id)
        return {**preview, "status": "imported", "patient_id": row.id}


@router.get("/fhir/history")
def history(s: S):
    return recent(s)


def recent(s):
    with engine.connect() as db:
        return [
            dict(r)
            for r in s.q(
                db,
                """SELECT e.id,patient_id,external_id,action,resource_type,total,e.created_at FROM fhir_events e
        JOIN patients p ON (p.tenant_id,p.id)=(e.tenant_id,e.patient_id)
        WHERE e.tenant_id=:t ORDER BY e.created_at DESC LIMIT 50""",
            )
        ]
