"""Private local blobs. API callers must pass the authenticated membership's tenant."""

from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid4


class Storage(Protocol):
    def put(self, tenant: UUID, content: bytes, media: str) -> UUID: ...
    def read(self, tenant: UUID, key: UUID) -> bytes: ...


class LocalStorage:
    def __init__(self, root: Path):
        self.root = root.resolve()

    def _path(self, tenant: UUID, key: UUID) -> Path:
        target = self.root / UUID(str(tenant)).hex / UUID(str(key)).hex
        if (
            target.resolve() != target
            or target.is_symlink()
            or target.parent.is_symlink()
        ):
            raise ValueError("Unsafe storage path")
        return target

    def put(self, tenant: UUID, content: bytes, media: str) -> UUID:
        if not 0 < len(content) <= 10 * 1024 * 1024:
            raise ValueError("Invalid size")
        if media == "text/plain":
            if (
                content.startswith(b"%PDF-")
                or b"\x00" in content
                or not content.decode("utf8").strip()
            ):
                raise ValueError("Invalid text")
        elif media != "application/pdf" or not (
            content.startswith(b"%PDF-") and content.rstrip().endswith(b"%%EOF")
        ):
            raise ValueError("Invalid format")
        key = uuid4()
        path = self._path(tenant, key)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open("xb") as blob:
            blob.write(content)
        return key

    def read(self, tenant: UUID, key: UUID) -> bytes:
        return self._path(tenant, key).read_bytes()
