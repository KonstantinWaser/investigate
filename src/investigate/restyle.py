"""Bring stored Runs up to the current look when the host starts.

Two jobs, both safe to repeat and both skipping a Run whose data is missing or invalid:

* `redraw_reports` renders each Report again from its run folder (`item.md`, `result.md`,
  `run.json`, attachments and `followups.json`) when it lacks the current look's marker. The new
  file replaces the old one atomically; a folder with no valid result keeps its old file.
* `fill_overview_facts` gives an index entry that predates the summary, findings and citations
  fields those values, read from `result.json`.
"""

from __future__ import annotations

import json
from contextlib import suppress
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from investigate import history
from investigate.attachments import ATTACHMENTS_DIR, Attachment
from investigate.factcheck import KIND as FACT_CHECK
from investigate.followup import read_followups, write_atomic
from investigate.report import (
    FOLLOWUPS_CLOSE,
    FOLLOWUPS_OPEN,
    LOOK_MARK,
    ReportInput,
    render_followups,
    render_report,
)
from investigate.result import parse_result
from investigate.service import overview_facts

_FINISHED = ("completed", "partial", "failed")


def _json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _attachments(folder: Path, listed: object) -> tuple[Attachment, ...]:
    """The attachments run.json lists that are still in the folder, as the Report shows them."""
    found = []
    for item in listed if isinstance(listed, list) else []:
        name = item.get("name") if isinstance(item, dict) else None
        path = folder / ATTACHMENTS_DIR / str(name)
        if not isinstance(name, str) or not path.is_file():
            continue
        suffix = Path(name).suffix.lower()
        is_image = suffix in {".png", ".jpg", ".jpeg", ".gif", ".webp"}
        found.append(Attachment(name, path.stat().st_size, is_image))
    return tuple(found)


def _parsed_at(created: str) -> str:
    try:
        datetime.fromisoformat(created)
    except (TypeError, ValueError):
        return datetime.now(UTC).isoformat(timespec="seconds")
    return created


def redraw_report(folder: Path) -> bool:
    """Draw one Report again. False when it already has the look or the folder has no valid
    data, and the old file stays."""
    report = folder / "report.html"
    try:
        old = report.read_text(encoding="utf-8")
    except OSError:
        return False
    if LOOK_MARK in old:
        return False
    run = _json(folder / "run.json")
    kind = run.get("kind")
    status = run.get("status")
    if not isinstance(kind, str) or status not in _FINISHED:
        return False
    try:
        text = (folder / "result.md").read_text(encoding="utf-8", errors="replace")
        item = (folder / "item.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    parsed = parse_result(text, fact_check=kind == FACT_CHECK)
    if parsed.structured is None:
        return False
    notes = run.get("notes")
    promoted = run.get("promoted_from")
    data = ReportInput(
        title=str(run.get("title") or parsed.structured.title),
        item=item,
        kind=kind,
        depth=str(run.get("depth") or ""),
        status=str(status),
        created=_parsed_at(str(run.get("created") or "")),
        result=parsed,
        contexts=tuple(r.context for r in parsed.structured.relevance),
        attachments=_attachments(folder, run.get("attachments")),
        notes=tuple(str(n) for n in notes) if isinstance(notes, list) else (),
        run_id=folder.name,
        promoted_from=promoted if isinstance(promoted, str) else None,
    )
    html = render_report(data)
    followups = read_followups(folder)
    if followups:
        start = html.index(FOLLOWUPS_OPEN) + len(FOLLOWUPS_OPEN)
        end = html.index(FOLLOWUPS_CLOSE, start)
        html = html[:start] + render_followups(followups) + html[end:]
    write_atomic(report, html)
    return True


def redraw_reports(home: Path) -> list[str]:
    """Redraw every finished Run's Report that still has the old look. Returns the ids redrawn."""
    redrawn = []
    for entry in history.load_entries(home):
        if entry.status not in _FINISHED:
            continue
        with suppress(Exception):  # one bad folder must not keep the host from starting
            if redraw_report(home / "runs" / entry.id):
                redrawn.append(entry.id)
    return redrawn


def fill_overview_facts(home: Path) -> list[str]:
    """Fill summary, findings and citations of entries that lack them. Returns the ids filled."""
    filled = []
    for entry in history.load_entries(home):
        if entry.summary or entry.status not in _FINISHED:
            continue
        data = _json(home / "runs" / entry.id / "result.json")
        parsed = parse_result(
            "```json\n" + json.dumps(data) + "\n```", fact_check=entry.kind == FACT_CHECK
        )
        facts = overview_facts(parsed.structured)
        if facts:
            with suppress(Exception):
                history.upsert(home, replace(entry, **facts))
                filled.append(entry.id)
    return filled


def restyle(home: Path) -> None:
    """Both jobs, in this order, for the host's start-up."""
    with suppress(Exception):
        fill_overview_facts(home)
    redraw_reports(home)
