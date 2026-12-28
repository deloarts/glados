"""
The places Glados keeps files, as Ark's source list names them.

Every source has a stable id that a restore uses to put each file back where
it belongs, so the ids never change: `db` for the database, and the provider
names `local` for the files volume and `s3` for the bucket.
"""

import hashlib
import hmac
import json
from collections.abc import Mapping
from collections.abc import Sequence
from dataclasses import dataclass
from dataclasses import field
from typing import Any


@dataclass(frozen=True, slots=True)
class Source:
    """One entry of the source list; `fields` holds every other key Ark expects, secrets too."""

    id: str
    kind: str
    fields: Mapping[str, Any] = field(default_factory=dict)

    def payload(self) -> dict[str, Any]:
        return {"id": self.id, "kind": self.kind, **self.fields}


@dataclass(frozen=True, slots=True)
class SourceCheck:
    """Ark's answer for one source of a list it stored."""

    id: str
    reachable: bool | None
    error: str | None


def fingerprint(sources: Sequence[Source], key: bytes) -> str:
    """A keyed hash of the full list, secrets included, so a changed key counts as a change.

    It is stored next to the generation; keying it keeps the stored value
    from confirming a guessed secret.
    """
    canonical = json.dumps(
        sorted((source.payload() for source in sources), key=lambda entry: str(entry["id"])),
        sort_keys=True,
        separators=(",", ":"),
    )
    return hmac.new(key, canonical.encode(), hashlib.sha256).hexdigest()
