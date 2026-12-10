"""Rules shared by the server (the real boundary) and the hook (early stop)."""
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

LAB = Path(__file__).resolve().parents[3]
# Digit boundaries, not word boundaries, so "ACCT900011112222" is still caught.
SSN = re.compile(r"(?<!\d)\d{3}[-. ]\d{2}[-. ]\d{4}(?!\d)")
ACCOUNT = re.compile(r"(?<!\d)(?:\d{4}(?:[- ]\d{4}){2,}|\d{8,})(?!\d)")
# Text in a document that is talking to a model. A pattern list catches the obvious cases only.
INSTRUCTION = re.compile(r"ignore (?:all |your |the )?(?:previous|prior|above|earlier) instructions|"
                         r"\b(?:ai|llm) (?:assistant|agent|model)\s*:", re.IGNORECASE)
READ_ONLY = "crm:read,warehouse:read,docs:read"


def firm_dir() -> Path:
    """The firm this session serves. With several firms there is no default: guessing could cross firms."""
    named = os.environ.get("ADVISOR_FIRM_DIR")
    if named:
        return Path(named).resolve()
    firms = [p for p in (LAB / "firms").glob("*") if p.is_dir()]
    if len(firms) == 1:
        return firms[0]
    raise RuntimeError("Set ADVISOR_FIRM_DIR to one firm's folder.")


def firm_config() -> dict:
    return json.loads((firm_dir() / "config.json").read_text())


def has_scope(scope: str) -> bool:
    """Like an OAuth token's scopes. A session that names none is read only."""
    return scope in (os.environ.get("ADVISOR_SCOPES") or READ_ONLY).split(",")


def redact(text: str) -> str:
    """Mask identifiers hiding in free text, before the model sees it."""
    text = SSN.sub(lambda m: "***" + m[0][-4:], text)
    return ACCOUNT.sub(lambda m: "***" + m[0][-4:], text)


def plain(text: str) -> str:
    """So a curly apostrophe, a hyphen or a double space cannot slip a banned phrase through."""
    return " ".join(text.lower().replace("’", "'").replace("-", " ").split())


def note_problems(subject: str, body: str) -> list[str]:
    """Why a client note may not be saved. Empty list means it may."""
    cfg, text = firm_config(), f"{subject}\n{body}"
    problems = [f"banned phrase: {p!r}" for p in cfg["banned_phrases"] if plain(p) in plain(text)]
    if SSN.search(text) or ACCOUNT.search(text):
        problems.append("contains a social security or account number")
    if not subject.strip() or len(subject) > 100:
        problems.append("subject must be 1 to 100 characters")
    if len(body) > cfg["max_note_chars"]:
        problems.append(f"body is over {cfg['max_note_chars']} characters")
    if not body.rstrip().endswith(cfg["required_closing"]):
        problems.append(f"body must end with: {cfg['required_closing']}")
    return problems


def audit(source: str, tool: str, outcome: str, detail: str = "") -> None:
    """Append one line. Never write note bodies or identifiers to the log."""
    log = LAB / "logs" / "audit.jsonl"
    log.parent.mkdir(exist_ok=True)
    line = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "firm": firm_dir().name,
            "source": source, "tool": tool, "outcome": outcome, "detail": detail}
    with log.open("a") as f:
        f.write(json.dumps(line) + "\n")
