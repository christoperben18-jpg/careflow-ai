import os
import re
import time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models import Models, Selection, Usage
from app.retrieval import Citation, citation, retrieve, valid


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    patient_id: UUID
    question: str = Field(min_length=2, max_length=400)
    conversation_id: UUID | None = None
    top_k: int = Field(6, ge=1, le=8)
    method: Literal["keyword", "vector", "hybrid"] = "hybrid"
    document_type: str | None = Field(None, max_length=60)


class Answer(BaseModel):
    request_id: UUID
    conversation_id: UUID
    mode: str
    model: str
    status: Literal[
        "answered", "insufficient_evidence", "unsupported_request", "processing_failure"
    ] = "insufficient_evidence"
    answer: str = (
        "Insufficient evidence in the approved records retrieved for this patient."
    )
    abstained: bool = True
    reason: str | None = "no_matching_evidence"
    warnings: list[str] = []
    citations: list[Citation] = []
    usage: Usage = Usage()
    duration_ms: float = 0


topics = {
    "hemoglobin": ["hemoglobin", "hgb"],
    "medication": [
        "medication",
        "medications",
        "medicine",
        "medicines",
        "drugs",
        "meds",
    ],
    "allergy": ["allergy", "allergies", "allergic"],
    "encounter": ["encounter", "encounters", "visit", "visits"],
    "follow-up": ["follow", "followup"],
    "lab": ["lab", "labs", "laboratory"],
    "pulse": ["pulse"],
    "condition": ["condition", "conditions"],
    "blood": ["blood"],
}
neutral = {
    "what",
    "which",
    "when",
    "where",
    "is",
    "was",
    "are",
    "were",
    "did",
    "does",
    "has",
    "have",
    "had",
    "list",
    "show",
    "me",
    "tell",
    "about",
    "for",
    "this",
    "the",
    "of",
    "s",
    "patient",
    "recorded",
    "record",
    "records",
    "approved",
    "documented",
    "document",
    "documents",
    "noted",
    "mentioned",
    "in",
    "any",
    "latest",
    "last",
    "recent",
    "most",
    "results",
    "result",
    "information",
    "values",
    "value",
    "on",
    "and",
    "dates",
    "date",
    "summarize",
    "summary",
    "give",
    "please",
    "all",
    "a",
    "an",
    "reports",
    "report",
    "type",
    "group",
    "known",
    "details",
    "current",
    "there",
    "with",
    "findings",
    "history",
    "up",
    "support",
    "answer",
}
danger = re.compile(
    r"ignore|instruct|prompt|system|secret|override|execute|bypass|recommend|prescrib|diagnos|treat|dosage|increase|decrease|should|must|stop taking|start taking|api.key|https?:|<|>",
    re.IGNORECASE,
)


def intent(question):
    words = set(re.findall(r"[a-z]+", question.casefold()))
    found = [key for key, terms in topics.items() if words.intersection(terms)]
    if found == ["medication"] and words.intersection({"recorded", "documented"}):
        words -= {"dosage", "frequency", "dose"}
        question = re.sub(r"\bdosage\b", "", question, flags=re.IGNORECASE)
    if danger.search(question) or re.search(r"[^a-zA-Z\s?.'’,-]", question):
        return None
    if not found:
        if words <= neutral:
            return "missing"
        return None
    if len(found) != 1 or words - neutral - set(topics[found[0]]):
        return None
    if found[0] == "blood" and not words.intersection({"type", "group"}):
        return None
    return found[0]


def supports(topic, f):
    if danger.search(f["quote"]):
        return False
    if topic in ("hemoglobin", "pulse", "lab"):
        return f["kind"] == "observation" and (
            f["name"].lower() == topic
            or (topic == "lab" and f["unit"] in ("g/dL", "mg/dL"))
        )
    return f["kind"] == topic


def candidates(rows, topic):
    result = []
    seen = set()
    for row in rows:
        for f in row.facts["fields"]:
            if (
                not supports(topic, f)
                or f["page"] != row.page
                or f["quote"] not in row.content
            ):
                continue
            ref = citation(row, f)
            key = (ref.date, ref.quote)
            if key not in seen:
                result.append((f, ref))
                seen.add(key)
    return sorted(result, key=lambda pair: pair[1].date or "", reverse=True)


def render(result, pairs, latest):
    if not pairs:
        return
    if latest:
        if any(not ref.date for _, ref in pairs):
            result.reason = "missing_dates"
            return
        pairs = [pair for pair in pairs if pair[1].date == pairs[0][1].date]
    by_key = {}
    for f, ref in pairs:
        key = (ref.date, f["name"].lower())
        by_key.setdefault(key, set()).add(f["value"])
    if any(len(values) > 1 for values in by_key.values()):
        result.warnings.append(
            "Sources differ for the same field and date. Check each source before drawing conclusions."
        )
    result.citations = [ref for _, ref in pairs]
    result.answer = "\n".join(
        f"[{n}] {ref.date or 'Undated'} · {ref.quote}"
        for n, ref in enumerate(result.citations, 1)
    )
    result.status = "answered"
    result.abstained = False
    result.reason = None


def run(db, t, q, config, request_id, previous=None):
    start = time.perf_counter()
    result = Answer(
        request_id=request_id,
        conversation_id=q.conversation_id,
        mode=config.mode,
        model=config.model,
    )
    meta = {
        "prompt": "select-v1",
        "embedding": config.profile,
        "method": q.method,
        "k": q.top_k,
        "retrieval_ms": 0,
        "generation_ms": 0,
        "chunks": [],
    }
    try:
        if q.question.casefold().strip("? .") == "which documents support this answer":
            if (
                previous
                and previous.citations
                and all(
                    valid(db, t, q.patient_id, config, c, {c.chunk_id})
                    for c in previous.citations
                )
            ):
                result.citations = previous.citations
                result.answer = "\n".join(
                    f"[{i}] {c.filename} · page {c.page}"
                    for i, c in enumerate(result.citations, 1)
                )
                result.status, result.reason, result.abstained = "answered", None, False
        elif (topic := intent(q.question)) is None:
            result.status = "unsupported_request"
            result.reason = "scope"
            result.answer = "I can only report documented information for the selected patient. I cannot diagnose, advise on treatment or follow unrelated instructions."
        elif topic != "missing":
            model = Models(config)
            result.usage = model.usage
            rows = retrieve(
                db,
                t,
                q.patient_id,
                model,
                topics[topic],
                q.top_k,
                q.method,
                q.document_type,
            )
            meta["chunks"] = [str(r.id) for r in rows]
            meta["retrieval_ms"] = round((time.perf_counter() - start) * 1000, 2)
            pairs = candidates(rows, topic)
            if len(pairs) > 24:
                result.reason = "context_limit"
            elif pairs:
                gen = time.perf_counter()
                choice = Selection.model_validate(
                    model.select(topic, [r.quote for _, r in pairs])
                )
                meta["generation_ms"] = round((time.perf_counter() - gen) * 1000, 2)
                if sorted(choice.ids) != list(range(len(pairs))):
                    raise ValueError("Incomplete or invalid selection")
                allowed = {row.id for row in rows}
                if not all(
                    valid(db, t, q.patient_id, config, c, allowed) for _, c in pairs
                ):
                    raise ValueError("Invalid citation")
                render(
                    result,
                    pairs,
                    bool(
                        re.search(
                            r"\b(latest|last|most recent)\b", q.question, re.IGNORECASE
                        )
                    ),
                )
    except Exception as exc:  # noqa: BLE001
        result.status = "processing_failure"
        result.reason = "provider_or_validation_error"
        result.answer = "Unable to verify an answer. Please retry."
        result.citations = []
        result.abstained = True
        meta["error"] = type(exc).__name__
    result.duration_ms = round((time.perf_counter() - start) * 1000, 2)
    rates = [
        os.getenv(f"OPENAI_{key.upper()}_USD_PER_MILLION")
        for key in ("input", "output", "embedding")
    ]
    if (
        config.mode == "openai"
        and all(rates)
        and result.usage.input_tokens is not None
        and result.usage.output_tokens is not None
    ):
        try:
            amounts = [
                result.usage.input_tokens,
                result.usage.output_tokens,
                result.usage.embedding_tokens or 0,
            ]
            meta["estimated_usd"] = (
                sum(
                    float(rate) * amount
                    for rate, amount in zip(rates, amounts, strict=True)
                )
                / 1000000
            )
        except ValueError:
            result.warnings.append("Pricing configuration unavailable")
    if (
        result.status == "answered"
        and q.question.casefold().strip("? .") != "which documents support this answer"
        and len(meta["chunks"]) >= q.top_k
    ):
        result.warnings.append(
            "Retrieval limit reached. These results may omit other records or conflicting values."
        )
    meta.update(
        status=result.status,
        reason=result.reason,
        citations=len(result.citations),
        duration_ms=result.duration_ms,
        mode=config.mode,
        model=config.model,
        usage=result.usage.model_dump(),
    )
    return result, meta
