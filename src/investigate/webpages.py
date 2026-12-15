"""HTML for the History page. Every value from an index entry or the query is escaped."""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, tzinfo
from html import escape
from urllib.parse import quote

from investigate import theme
from investigate.history import HistoryEntry

KIND_LABELS = theme.KIND_LABELS
VERDICT_LABELS = theme.VERDICT_LABELS

_CSS = theme.style()


@dataclass(frozen=True)
class Filters:
    q: str = ""
    kind: str = ""
    verdict: str = ""
    since: str = ""  # YYYY-MM-DD, inclusive
    until: str = ""  # YYYY-MM-DD, inclusive


def local_day(created: str, tz: tzinfo | None = None) -> str:
    """The calendar day (YYYY-MM-DD) of an ISO timestamp in local time. A timestamp without an
    offset is UTC. Empty when it cannot be parsed."""
    try:
        moment = datetime.fromisoformat(created)
    except (TypeError, ValueError):
        return ""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(tz).strftime("%Y-%m-%d")


def local_minute(created: str) -> str:
    try:
        moment = datetime.fromisoformat(created)
    except (TypeError, ValueError):
        return str(created)[:16]
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone().strftime("%Y-%m-%d %H:%M")


def _clean(e: HistoryEntry) -> HistoryEntry:
    """Coerce a hand-edited or newer-version entry so rendering cannot raise."""
    verdicts = e.verdicts
    if isinstance(verdicts, dict):
        verdicts = {str(k): v for k, v in verdicts.items() if isinstance(v, int)}
    else:
        verdicts = None
    created = e.created if isinstance(e.created, str) else ""
    return replace(
        e,
        id=str(e.id),
        kind=str(e.kind),
        depth=str(e.depth),
        status=str(e.status),
        title=str(e.title),
        created=created,
        verdicts=verdicts,
        summary=e.summary if isinstance(e.summary, str) else "",
        findings=e.findings if isinstance(e.findings, int) else 0,
        citations=e.citations if isinstance(e.citations, int) else 0,
    )


def apply_filters(entries: Sequence[HistoryEntry], f: Filters) -> list[HistoryEntry]:
    """Newest first, then filtered by kind, Verdict, date range and a title search."""
    needle = f.q.strip().lower()
    out = []
    for e in sorted((_clean(e) for e in entries), key=lambda e: e.created, reverse=True):
        day = local_day(e.created)
        if f.kind and e.kind != f.kind:
            continue
        if f.verdict and not (e.verdicts or {}).get(f.verdict):
            continue
        if f.since and (not day or day < f.since):
            continue
        if f.until and (not day or day > f.until):
            continue
        if needle and needle not in e.title.lower():
            continue
        out.append(e)
    return out


def _options(choices: dict[str, str], selected: str, blank: str) -> str:
    rows = [f'<option value="">{escape(blank)}</option>']
    for value, label in choices.items():
        sel = " selected" if value == selected else ""
        rows.append(f'<option value="{escape(value)}"{sel}>{escape(label)}</option>')
    return "".join(rows)


_FINISHED = ("completed", "partial", "failed")


def _moment(created: str) -> datetime | None:
    try:
        moment = datetime.fromisoformat(created)
    except (TypeError, ValueError):
        return None
    return (moment if moment.tzinfo else moment.replace(tzinfo=UTC)).astimezone()


def _short_date(created: str) -> str:
    moment = _moment(created)
    return theme.short_date(moment) if moment else ""


def _long_date(created: str) -> str:
    moment = _moment(created)
    return theme.long_date(moment) if moment else ""


def _counts(e: HistoryEntry) -> str:
    """Verdict counts for a Fact-check, each with its icon and word."""
    parts = "".join(
        f'<span class="{theme.verdict_class(v)}">{theme.verdict_icon(v)}'
        f"{n} {escape(VERDICT_LABELS.get(v, v))}</span>"
        for v, n in (e.verdicts or {}).items()
        if isinstance(n, int)
    )
    return f'<div class="ct">{parts}</div>' if parts else ""


def _facts(e: HistoryEntry) -> str:
    """Plain words for what a Run found; empty for a Run with no result."""
    if e.verdicts:
        return ", ".join(
            f"{n} {VERDICT_LABELS.get(v, v)}" for v, n in e.verdicts.items() if isinstance(n, int)
        )
    if e.findings:
        noun = ("Aussage", "Aussagen") if e.kind == "fact-check" else ("Ergebnis", "Ergebnisse")
        quellen = theme.count(e.citations, "Quelle", "Quellen")
        return f"{theme.count(e.findings, *noun)}, {quellen}"
    return ""


def _state_mark(e: HistoryEntry) -> str:
    if e.status in ("failed", "partial"):
        return f'<span class="st {e.status}">{theme.STATUS_LABELS[e.status]}</span>'
    return ""


def _summary(e: HistoryEntry) -> str:
    if e.summary:
        return escape(e.summary)
    if e.status == "failed":
        return "Dieser Lauf ist fehlgeschlagen. Der Bericht nennt den Grund."
    if e.status == "partial":
        return "Am Zeitlimit gestoppt. Der Bericht enthält, was bis dahin geschrieben war."
    return ""


def _depth(e: HistoryEntry) -> str:
    return theme.DEPTH_LABELS.get(e.depth, e.depth)


def _href(e: HistoryEntry) -> str:
    return f"/runs/{escape(quote(e.id, safe=''), quote=True)}/"


def _latest(e: HistoryEntry) -> str:
    kind = escape(KIND_LABELS.get(e.kind, e.kind))
    slip = "".join(
        f"<span>{escape(text)}</span>"
        for text in (_facts(e), f"Tiefe: {theme.DEPTH_LABELS.get(e.depth, e.depth)}")
        if text
    )
    counts = _counts(e)
    return (
        f'<div class="fold big"><span class="tab">{kind}, {escape(_short_date(e.created))}</span>'
        f'<a class="bk" href="{_href(e)}"><span class="under"></span><div class="sheet">'
        f'{theme.CLIP}<p class="meta">Neuester Bericht, {escape(_long_date(e.created))}</p>'
        f'<h2>{escape(e.title)}</h2><p class="s">{_state_mark(e)}{_summary(e)}</p>'
        f'{counts}<div class="slip">{slip}</div></div></a></div>'
    )


def _folder(e: HistoryEntry) -> str:
    kind = escape(KIND_LABELS.get(e.kind, e.kind))
    meta = _counts(e) or (f'<p class="meta">{escape(_facts(e))}</p>' if _facts(e) else "")
    return (
        f'<div class="fold"><span class="tab">{kind}</span><a class="bk" href="{_href(e)}">'
        f'<div class="sheet"><h3>{escape(e.title)}</h3>'
        f'<p class="clamp">{_state_mark(e)}{_summary(e)}</p>{meta}</div></a></div>'
    )


def _working(
    e: HistoryEntry, limits: dict[str, int], now: datetime, active: Collection[str]
) -> str:
    """A running or queued Run as a card with its progress against the Depth's time limit."""
    if e.status == "queued":
        return (
            f'<div class="card"><p class="meta">Wartet, {escape(_depth(e))}</p>'
            f"<h3>{escape(e.title)}</h3></div>"
        )
    started = _moment(e.created)
    limit = limits.get(e.depth)
    minutes = max(0, int((now - started).total_seconds() // 60)) if started else 0
    if limit:
        pct = min(100, int(100 * minutes / limit))
        bar = (
            f'<div class="bar" role="img" aria-label="{minutes} von {limit} Minuten">'
            f'<i style="width:{pct}%"></i></div>'
        )
        text = f"{minutes} von {limit} Minuten"
    else:
        bar, text = "", f"bisher {minutes} Minuten"
    return (
        f'<div class="card"><p class="meta">Läuft gerade, {escape(_depth(e))}</p>'
        f'<h3>{escape(e.title)}</h3>{bar}<p class="meta">{text}</p></div>'
    )


def _drawer_row(e: HistoryEntry, active: Collection[str]) -> str:
    rid = escape(e.id, quote=True)
    kind = escape(KIND_LABELS.get(e.kind, e.kind))
    if e.status in ("running", "queued"):
        state = f'<span class="busy">{theme.STATUS_LABELS[e.status]}</span>'
    else:
        state = _state_mark(e)
    if e.id in active:
        action = '<span class="meta busy">in Arbeit</span>'
    else:
        action = (
            f'<form method="post" action="/runs/{escape(quote(e.id, safe=""), quote=True)}/delete" '
            "onsubmit=\"return confirm('Diesen Lauf und seinen Ordner löschen?')\">"
            f'<button type="submit" aria-label="{rid} löschen">Löschen</button></form>'
        )
    facts = escape(_facts(e))
    return (
        f'<div class="fl">'
        f'<span class="t">{escape(_short_date(e.created) or "Lauf")}</span><div class="b">'
        f'<a href="{_href(e)}">{state}{escape(e.title)}</a>'
        f'<i class="f">{kind}, {escape(_depth(e))}'
        f"{', ' + facts if facts else ''}</i>{action}</div></div>"
    )


def _filter_form(f: Filters) -> str:
    kinds = _options(KIND_LABELS, f.kind, "Jede Art")
    verdicts = _options(VERDICT_LABELS, f.verdict, "Jedes Urteil")
    return (
        '<form class="filters" method="get" action="/" '
        'onchange="this.requestSubmit()">'
        '<input type="search" name="q" placeholder="Titel suchen" aria-label="Titel suchen" '
        f'value="{escape(f.q, quote=True)}">'
        f'<select name="kind" aria-label="Art">{kinds}</select>'
        f'<select name="verdict" aria-label="Urteil">{verdicts}</select>'
        f'<input type="date" name="since" value="{escape(f.since, quote=True)}" title="Von" '
        'aria-label="Von">'
        f'<input type="date" name="until" value="{escape(f.until, quote=True)}" title="Bis" '
        'aria-label="Bis">'
        '<noscript><button type="submit">Filtern</button></noscript> '
        '<a href="/">Zurücksetzen</a></form>'
    )


def _start_card() -> str:
    return (
        '<div><a href="/capture" class="card blank"><span class="ttl">'
        f"{theme._PLUS} Neue Recherche</span>"
        '<p class="ph">Link, Text oder Datei einfügen</p><p class="ph last">&nbsp;</p>'
        f'</a><div class="dep">{theme.depth_buttons()}</div></div>'
    )


def history_page(
    entries: Sequence[HistoryEntry],
    f: Filters,
    active: Collection[str],
    total: int,
    notices: Sequence[str] = (),
    *,
    everything: Sequence[HistoryEntry] | None = None,
    limits: dict[str, int] | None = None,
    now: datetime | None = None,
) -> str:
    """The overview. `entries` are the Runs that pass the filters (the All Runs drawer);
    `everything` is every Run, for the latest Report, what is running and the recent ones."""
    pool = sorted(
        (_clean(e) for e in (entries if everything is None else everything)),
        key=lambda e: e.created,
        reverse=True,
    )
    banner = "".join(f'<div class="notice">{escape(str(n))}</div>' for n in notices)
    refresh = (
        '<meta http-equiv="refresh" content="5">'
        if any(e.status in ("running", "queued") for e in pool)
        else ""
    )
    reports = [e for e in pool if e.status in ("completed", "partial")]
    latest = reports[0] if reports else None
    recent = [e for e in pool if e.status in _FINISHED and e is not latest][:3]
    working = [e for e in pool if e.status in ("running", "queued")]
    now = now or datetime.now(UTC)
    tray = _start_card() + "".join(_working(e, limits or {}, now, active) for e in working)
    if latest:
        top = (
            f'<section class="desk">{_latest(latest)}<div class="tray first">{tray}</div></section>'
        )
    elif not pool:
        top = (
            '<section class="empty"><h2>Noch keine Läufe</h2>'
            "<p>Drücke „Neue Recherche“ oder wähle unten eine Tiefe. "
            "Ein fertiger Bericht erscheint hier.</p>"
            f'<div class="tray first">{tray}</div></section>'
        )
    else:
        top = f'<section class="empty"><div class="tray">{tray}</div></section>'
    three = (
        f'<section class="three">{"".join(_folder(e) for e in recent)}</section>' if recent else ""
    )
    if entries:
        rows = "".join(_drawer_row(e, active) for e in entries)
    elif total:
        rows = '<p class="none">Kein Lauf passt zu diesen Filtern.</p>'
    else:
        rows = '<p class="none">Noch keine Läufe.</p>'
    drawer = (
        f'<section class="drawer" id="runs"><div class="dh"><h2>Alle Läufe</h2>'
        f"{_filter_form(f)}</div>{rows}</section>"
    )
    body = f'<div class="notes">{banner}</div>' if banner else ""
    return theme.document(
        "Investigate", f"{body}{top}{three}{drawer}", head=refresh, nav=theme.chrome("overview")
    )
