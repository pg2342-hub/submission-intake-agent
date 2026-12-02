"""Load one submission: the producer's email and its attachments, as files and as plain text."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from email.utils import parsedate_to_datetime
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "data" / "cases"


def norm(s: str) -> str:
    s = s.lower().replace("’", "'")
    s = re.sub(r"\s*:\s*", ": ", s)
    return re.sub(r"\s+", " ", s).strip()


@dataclass
class Submission:
    id: str
    email: str
    attachments: dict[str, Path] = field(default_factory=dict)
    text: dict[str, str] = field(default_factory=dict)  # source name -> text ("email" or a file name)

    @property
    def received(self) -> date | None:
        """The day the producer's email arrived, from its Date header."""
        m = re.search(r"^Date: (.+)$", self.email, re.M)
        try:
            return parsedate_to_datetime(m.group(1)).date() if m else None
        except (TypeError, ValueError):
            return None

    @classmethod
    def load(cls, case_id: str, root: Path = CASES) -> "Submission":
        d = root / case_id
        email = (d / "email.txt").read_text(encoding="utf-8")
        files = {p.name: p for p in sorted(d.glob("*.pdf"))}
        text = {"email": email}
        for name, p in files.items():
            text[name] = "\n".join(page.extract_text() or "" for page in PdfReader(p).pages)
        return cls(case_id, email, files, text)

    def contains(self, source: str, quote: str) -> bool:
        return bool(quote.strip()) and source in self.text and norm(quote) in norm(self.text[source])
