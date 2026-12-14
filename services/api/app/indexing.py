import hashlib
import json
import re
from uuid import uuid5

from app.db import engine
from app.models import Models, settings
from app.workflow import query


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def split_page(source, config):
    spans = list(re.finditer(r"\S{1,64}", source))
    start = 0
    while start < len(spans):
        stop = min(start + config.size, len(spans))
        if stop < len(spans):
            for i in range(stop, start + max(config.overlap, config.size // 2), -1):
                if "\n" in source[spans[i - 1].end() : spans[i].start()]:
                    stop = i
                    break
        a, b = spans[start].start(), spans[stop - 1].end()
        yield a, b, source[a:b]
        if stop == len(spans):
            break
        start = stop - config.overlap


def index_next(db, config, only=None):
    row = query(
        db,
        """SELECT i.* FROM evidence_indexes i JOIN documents d ON d.id=i.document_id
    WHERE d.status='approved' AND i.version=d.version AND
    (i.status='queued' OR i.profile IS DISTINCT FROM :profile)
    AND (CAST(:only AS uuid) IS NULL OR i.document_id=:only)
    ORDER BY i.updated_at LIMIT 1 FOR UPDATE OF i SKIP LOCKED""",
        profile=config.profile,
        only=only,
    ).first()
    if not row:
        return False
    args = {"t": row.tenant_id, "d": row.document_id, "profile": config.profile}
    attempts = (row.attempts if row.profile == config.profile else 0) + 1
    try:
        with db.begin_nested():
            model = Models(config)
            pages = query(
                db,
                "SELECT page_number,content FROM document_pages WHERE tenant_id=:t AND document_id=:d ORDER BY page_number",
                **args,
            ).all()
            chunks = [
                (p.page_number, a, b, value)
                for p in pages
                for a, b, value in split_page(p.content, config)
            ]
            if not chunks or len(chunks) > 1000:
                raise ValueError("Invalid chunk count")
            query(
                db, "DELETE FROM chunks WHERE tenant_id=:t AND document_id=:d", **args
            )
            for first in range(0, len(chunks), 16):
                batch = chunks[first : first + 16]
                vectors = model.embed([" ".join(c[3].split()) for c in batch])
                for n, ((page, a, b, value), vector) in enumerate(
                    zip(batch, vectors, strict=True), first
                ):
                    sha = digest(value)
                    key = uuid5(
                        row.document_id,
                        f"{row.version}:{page}:{a}:{b}:{sha}:{config.profile}",
                    )
                    query(
                        db,
                        """INSERT INTO chunks(id,tenant_id,patient_id,document_id,version,page,ordinal,start_pos,end_pos,
                    content,digest,profile,embedding_model,dimensions,embedding)
                    VALUES(:key,:t,:p,:d,:v,:page,:n,:a,:b,:value,:sha,:profile,:model,256,CAST(:vec AS vector))""",
                        **args,
                        key=key,
                        p=row.patient_id,
                        v=row.version,
                        page=page,
                        n=n,
                        a=a,
                        b=b,
                        value=value,
                        sha=sha,
                        model=config.embedding,
                        vec=json.dumps(vector),
                    )
        status, error = "ready", None
    except Exception as exc:  # noqa: BLE001
        status, error = ("failed" if attempts >= 3 else "queued"), type(exc).__name__
    query(
        db,
        """UPDATE evidence_indexes SET status=:status,error=:error,profile=:profile,attempts=:attempts,updated_at=now()
    WHERE tenant_id=:t AND document_id=:d""",
        **args,
        status=status,
        error=error,
        attempts=attempts,
    )
    return True


def tick():
    with engine.begin() as db:
        return index_next(db, settings())


if __name__ == "__main__":
    while tick():
        pass
