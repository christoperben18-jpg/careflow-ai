from datetime import date
from uuid import NAMESPACE_DNS, uuid5

from app.db import engine
from app.extract import types
from app.workflow import audit, decide, enqueue, process, query


def populate():
    for org in ["North", "South"]:
        t = uuid5(NAMESPACE_DNS, org + ".test")
        actor = uuid5(NAMESPACE_DNS, "membership.admin@" + org.lower() + ".test")
        for i, (first, last) in enumerate(
            zip(
                [
                    "Alex",
                    "Mia",
                    "Noah",
                    "Ava",
                    "Eli",
                    "Kai",
                    "Jade",
                    "Sam",
                    "Remy",
                    "Iris",
                    "Leo",
                    "Robin",
                ],
                [
                    "Morgan",
                    "Lane",
                    "Brooks",
                    "Ellis",
                    "Chen",
                    "Kim",
                    "Davis",
                    "Park",
                    "Silva",
                    "Wells",
                    "Harper",
                    "Patel",
                ],
                strict=True,
            )
        ):
            if org == "South":
                first = "Taylor" if i == 0 else first
            mrn = f"{org[0]}-DEMO-{i + 1:03}"
            p = uuid5(t, mrn)
            with engine.begin() as db:
                if query(
                    db,
                    """INSERT INTO patients(id,tenant_id,external_id,first_name,last_name,birth_date,demographic,contact)
                VALUES(:p,:t,:mrn,:first,:last,:dob,'English',:email) ON CONFLICT DO NOTHING RETURNING id""",
                    p=p,
                    t=t,
                    mrn=mrn,
                    first=first,
                    last=last,
                    dob=date(1980 + i, 3, i + 1),
                    email=mrn.lower() + "@example.test",
                ).first():
                    audit(db, t, "Patient added", p, actor=actor)
            for j in range(4 if i == 0 else 2):
                kind = [0, 2, 3, 3][j] if i == 0 else (i + j) % 5
                when = (
                    "2025-02-15"
                    if j == 3
                    else "2025-01-15"
                    if j == 2
                    else f"2024-{i + 1:02}-{10 + j:02}"
                )
                detail = [
                    "Medication: Demo tablet A\nPulse: 72 bpm",
                    "Allergy: Example compound",
                    "Follow-up: Referral recorded",
                    "Hemoglobin: " + ("12.8" if j == 2 else "13.1") + " g/dL",
                    "Condition: Synthetic entry A",
                ][kind]
                data = f"SYNTHETIC\nPatient: {mrn}\nType: {types[kind]}\nDate: {when}\nEncounter: {when} outpatient\n{detail}\n".encode()
                with engine.begin() as db:
                    d = enqueue(
                        db,
                        t,
                        p,
                        types[kind] + " " + when + ".txt",
                        "text/plain",
                        data,
                        actor,
                    )
                if not d:
                    continue
                process((t, d, j == 2))
                if j == 0 or (i == 0 and j in (1, 3)) or i in (2, 6):
                    with engine.begin() as db:
                        reject = i in (2, 6) and j == 1
                        decide(
                            db,
                            t,
                            d,
                            actor,
                            "rejected" if reject else "approved",
                            1,
                            {},
                            "Incomplete synthetic submission" if reject else None,
                        )
