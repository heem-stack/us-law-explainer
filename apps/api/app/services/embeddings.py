"""Query-time embedding generation.

MVP placeholder: there is no production embedding model wired up in this
workstream (apps/api owns schema + API only). This produces a deterministic
pseudo-embedding from the query text purely so hybrid search / RRF can be
exercised end-to-end against the seeded fixtures. Swap this out for a real
embedding model call (matching whatever model produced `statute_version.
embedding` at ingestion time) before this is used against real data.
"""

import hashlib
import struct

from app.config import settings


def embed_query(text: str) -> list[float]:
    dim = settings.embedding_dim
    out: list[float] = []
    seed = text.encode("utf-8")
    counter = 0
    while len(out) < dim:
        digest = hashlib.sha256(seed + counter.to_bytes(4, "big")).digest()
        for i in range(0, len(digest) - 3, 4):
            if len(out) >= dim:
                break
            (value,) = struct.unpack(">I", digest[i : i + 4])
            out.append((value / 0xFFFFFFFF) * 2 - 1)
        counter += 1
    return out
