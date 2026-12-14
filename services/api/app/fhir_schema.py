"""Closed R4 collection profile. No resolution of external addresses."""

import re
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Text = Annotated[str, Field(pattern=r"^[^\x00-\x1f<>]+$", min_length=1, max_length=300)]
Id = Annotated[str, Field(pattern=r"^[A-Za-z0-9.-]{1,64}$")]


class Strict(BaseModel):
    @model_validator(mode="before")
    @classmethod
    def primitives(cls, values):
        if isinstance(values, dict):
            for key, value in values.items():
                if value is None:
                    raise ValueError("Omit unknown fields instead of null")
                if key in {
                    "birthDate",
                    "effectiveDateTime",
                    "recordedDate",
                    "start",
                } and not (
                    isinstance(value, str)
                    and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)
                ):
                    raise ValueError("Expected full ISO date")
                if key == "date" and (not isinstance(value, str) or "T" not in value):
                    raise ValueError("Expected ISO instant")
        return values

    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class Identifier(Strict):
    value: Annotated[str, Field(pattern=r"^[A-Z0-9-]{3,32}$")]
    system: Text | None = None


class Name(Strict):
    family: Text
    given: list[Text] = Field(min_length=1, max_length=1)


class Reference(Strict):
    reference: Text


class Coding(Strict):
    system: Text | None = None
    code: Text | None = None
    display: Text | None = None

    @model_validator(mode="after")
    def useful(self):
        if not self.display and not self.code:
            raise ValueError("Empty coding")
        return self


class Concept(Strict):
    text: Text
    coding: list[Coding] | None = Field(None, min_length=1, max_length=5)


class Resource(Strict):
    id: Id


class Patient(Resource):
    resourceType: Literal["Patient"]
    identifier: list[Identifier] = Field(min_length=1, max_length=1)
    name: list[Name] = Field(min_length=1, max_length=1)
    birthDate: date

    @model_validator(mode="after")
    def demographics(self):
        if self.birthDate >= date.today() or not all(
            re.fullmatch("[A-Za-z][A-Za-z '-]{0,49}", v)
            for v in (self.name[0].given[0], self.name[0].family)
        ):
            raise ValueError("Invalid demographics")
        return self


class Period(Strict):
    start: date


class Encounter(Resource):
    resourceType: Literal["Encounter"]
    status: Literal["unknown", "finished"]
    classification: Coding = Field(alias="class")
    subject: Reference
    type: list[Concept] = Field(min_length=1, max_length=1)
    period: Period | None = None


class Quantity(Strict):
    value: float = Field(strict=True)
    unit: Text
    code: Text | None = None
    system: Text | None = None

    @model_validator(mode="after")
    def quantity(self):
        if self.code and not self.system:
            raise ValueError("Unit code requires system")
        return self


class Clinical(Resource):
    subject: Reference
    encounter: Reference | None = None


class Observation(Clinical):
    derivedFrom: list[Reference] | None = Field(None, min_length=1, max_length=10)
    resourceType: Literal["Observation"]
    status: Literal["final", "unknown"]
    code: Concept
    valueQuantity: Quantity
    effectiveDateTime: date | None = None


class Medication(Clinical):
    resourceType: Literal["MedicationStatement"]
    status: Literal["unknown", "active", "completed"]
    medicationCodeableConcept: Concept
    effectiveDateTime: date | None = None
    encounter: None = None


class Condition(Clinical):
    resourceType: Literal["Condition"]
    code: Concept
    recordedDate: date | None = None


class Allergy(Resource):
    resourceType: Literal["AllergyIntolerance"]
    patient: Reference
    code: Concept
    recordedDate: date | None = None


class Attachment(Strict):
    title: Text
    contentType: Literal["text/plain", "application/pdf"]


class Content(Strict):
    attachment: Attachment


class Document(Resource):
    resourceType: Literal["DocumentReference"]
    subject: Reference
    status: Literal["current"]
    date: datetime
    content: list[Content] = Field(min_length=1, max_length=1)
    type: Concept
    description: Text | None = None

    @model_validator(mode="after")
    def timestamp(self):
        if not self.date.tzinfo:
            raise ValueError("Time zone required")
        return self


class Entry(Strict):
    fullUrl: Text | None = None
    resource: Annotated[
        Patient | Encounter | Observation | Medication | Condition | Allergy | Document,
        Field(discriminator="resourceType"),
    ]


class Bundle(Strict):
    resourceType: Literal["Bundle"]
    type: Literal["collection"]
    entry: list[Entry] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def references(self):
        resources = [e.resource for e in self.entry]
        patients = [r for r in resources if isinstance(r, Patient)]
        if len(patients) != 1:
            raise ValueError("Expected exactly one Patient")
        keys = {f"{r.resourceType}/{r.id}" for r in resources}
        if len(keys) != len(resources):
            raise ValueError("Duplicate resource id")
        for entry in self.entry:
            r = entry.resource
            if (
                entry.fullUrl
                and entry.fullUrl
                != f"https://careflow.example.test/fhir/{r.resourceType}/{r.id}"
            ):
                raise ValueError("Invalid fullUrl")
            if isinstance(r, Patient):
                continue
            ref = r.patient if isinstance(r, Allergy) else r.subject
            if ref.reference != f"Patient/{patients[0].id}":
                raise ValueError("Invalid patient reference")
            for source in getattr(r, "derivedFrom", None) or []:
                if (
                    not source.reference.startswith("DocumentReference/")
                    or source.reference not in keys
                ):
                    raise ValueError("Invalid source reference")
            enc = getattr(r, "encounter", None)
            if enc and (
                not enc.reference.startswith("Encounter/") or enc.reference not in keys
            ):
                raise ValueError("Invalid encounter reference")
        return self
