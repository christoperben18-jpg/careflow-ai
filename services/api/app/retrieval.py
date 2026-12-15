import json
from uuid import UUID

from pydantic import BaseModel

from app.indexing import digest
from app.workflow import query


class Citation(BaseModel):
    chunk_id: UUID
    document_id: UUID
    document_version: int
    filename: str
    page: int
    quote: str
    offset: int
    date: str | None
    date_quote: str | None
    date_page: int | None


BASE = """SELECT c.id,c.document_id,c.version,c.page,c.start_pos,c.end_pos,c.content,c.digest,c.embedding,
 d.created_at,d.filename,r.corrected_json AS facts
 FROM chunks c JOIN documents d ON (d.tenant_id,d.patient_id,d.id,d.version)=(c.tenant_id,c.patient_id,c.document_id,c.version)
 JOIN evidence_indexes i ON i.document_id=d.id AND i.status='ready' AND i.profile=c.profile AND i.version=d.version
 JOIN document_pages p ON (p.tenant_id,p.document_id,p.page_number)=(c.tenant_id,c.document_id,c.page)
 JOIN extraction_runs x ON (x.tenant_id,x.document_id)=(d.tenant_id,d.id)
 JOIN reviews r ON (r.tenant_id,r.extraction_id)=(x.tenant_id,x.id) AND r.decision='approved'
 WHERE c.tenant_id=:t AND c.patient_id=:p AND c.profile=:profile AND c.embedding_model=:embedding AND d.status='approved'
 AND substring(p.content FROM c.start_pos+1 FOR c.end_pos-c.start_pos)=c.content"""


def retrieve(db, t, p, model, terms, k, method="hybrid", kind=None):
    args = {
        "t": t,
        "p": p,
        "profile": model.config.profile,
        "embedding": model.config.embedding,
        "k": k,
        "terms": " | ".join(terms),
        "vec": json.dumps(
            model.embed([" ".join(terms)])[0]
            if method != "keyword"
            else [1] * model.config.dimensions
        ),
    }
    scope = BASE
    if kind:
        scope += " AND r.corrected_json->>'document_type'=:kind"
        args["kind"] = kind
    sql = (
        """WITH scoped AS MATERIALIZED ("""
        + scope
        + """), scores AS (
    SELECT *,embedding <=> CAST(:vec AS vector) distance,
    ts_rank_cd(to_tsvector('simple',content),to_tsquery('simple',:terms)) lexical FROM scoped),
    ranked AS (SELECT *,
    CASE WHEN :method='keyword' THEN 0 ELSE 1.0/(60+rank() OVER(ORDER BY distance)) END +
    CASE WHEN lexical=0 OR :method='vector' THEN 0 ELSE 1.0/(60+rank() OVER(ORDER BY lexical DESC)) END score
    FROM scores), unique_sources AS (
    SELECT *,row_number() OVER(PARTITION BY digest ORDER BY score DESC,created_at DESC,id) duplicate FROM ranked)
    SELECT id,document_id,version,page,start_pos,content,digest,filename,facts,score FROM unique_sources
    WHERE duplicate=1 AND score>0 AND (NOT :exact OR lexical>0) ORDER BY score DESC,id LIMIT :k"""
    )
    rows = query(
        db,
        sql,
        **args,
        method=method,
        exact=method == "hybrid" and model.config.mode == "offline",
    )
    result = []
    remaining = 24000
    seen = set()
    for row in rows:
        key = " ".join(row.content.split())
        if (
            key in seen
            or len(row.content) > remaining
            or digest(row.content) != row.digest
        ):
            continue
        seen.add(key)
        remaining -= len(row.content)
        result.append(row)
    return result


def source(db, t, p, config, key):
    return query(
        db,
        BASE + " AND c.id=:key",
        t=t,
        p=p,
        profile=config.profile,
        embedding=config.embedding,
        key=key,
    ).first()


def citation(row, fact):
    date = next(
        (
            f
            for f in row.facts["fields"]
            if f["kind"] == "date"
            and f["page"] == row.page
            and f["quote"] in row.content
        ),
        None,
    )
    return Citation(
        chunk_id=row.id,
        document_id=row.document_id,
        document_version=row.version,
        filename=row.filename,
        page=row.page,
        quote=fact["quote"],
        offset=row.start_pos + row.content.index(fact["quote"]),
        date=date["value"] if date else None,
        date_quote=date["quote"] if date else None,
        date_page=row.page if date else None,
    )


def valid(db, t, p, config, ref, allowed):
    if ref.chunk_id not in allowed:
        return False
    row = source(db, t, p, config, ref.chunk_id)
    if not row or digest(row.content) != row.digest:
        return False
    return any(
        f["page"] == row.page and f["quote"] in row.content and citation(row, f) == ref
        for f in row.facts["fields"]
    )
