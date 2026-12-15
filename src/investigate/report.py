"""Render the Report: one self-contained HTML page, the same template for every Run.

All agent text is escaped. The page has inline CSS, the look's fonts as data URIs and no scripts,
so viewing it makes no network request. The only images are the Item's own attached images, shown
as thumbnails by relative path into `attachments/` of the run folder the page sits in. Raw HTML in
the Markdown body is escaped and images in it are disabled.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from html import escape
from urllib.parse import quote, urlparse

from markdown_it import MarkdownIt

from investigate import theme
from investigate.attachments import Attachment
from investigate.result import ParsedResult, parse_result

_md = MarkdownIt("commonmark", {"html": False}).disable("image")

STATUS_NOTES = {
    "partial": "Dieser Lauf hat das Zeitlimit seiner Tiefe erreicht und wurde gestoppt. Der "
    "Bericht enthält, was der Agent bis dahin geschrieben hatte, und ist womöglich unvollständig.",
    "failed": "Dieser Lauf ist fehlgeschlagen. Den Fehler zeigt agent.log im Lauf-Ordner.",
}

# Comment markers in report.html. The page is a plain file; the Follow-up sections live between
# the first two, and the server swaps the third for the ask box (and adds a progress refresh at
# HEAD_MARK) only while serving, so the file view never shows a dead form.
FOLLOWUPS_OPEN = "<!--investigate:followups-->"
FOLLOWUPS_CLOSE = "<!--/investigate:followups-->"
FOLLOWUP_BOX = "<!--investigate:followup-box-->"
HEAD_MARK = "<!--investigate:head-->"
NAV_MARK = "<!--investigate:nav-->"  # the server swaps in the header with its links
# Written into every Report; a Report without it is drawn again at start-up (see `restyle`).
LOOK_PREFIX = "<!--investigate:look="
LOOK_MARK = LOOK_PREFIX + "3-->"


def render_followups(entries: list[dict]) -> str:
    """One dated section per stored Follow-up, in the order they were asked."""
    out = []
    for n, entry in enumerate(entries, 1):
        text = entry.get("text") or ""
        parsed = parse_result(text)
        structured = parsed.structured
        parts = [
            f'<section class="followup" id="followup-{n}">',
            f"<h2>Nachfrage {n}",
            f'<span class="meta">{escape(str(entry.get("asked", "")))}</span></h2>',
            f"<blockquote>{escape(str(entry.get('question', '')))}</blockquote>",
        ]
        if entry.get("note"):
            parts.append(f'<div class="notice">{escape(str(entry["note"]))}</div>')
        new_run = entry.get("new_run_id")
        if new_run:
            href = escape(quote(str(new_run), safe=""), quote=True)
            parts.append(
                f'<p>Die Antwort steht in einem neuen Lauf: <a class="lk" href="/runs/{href}/">'
                f"{escape(str(new_run))}</a></p>"
            )
        status = entry.get("status")
        if status == "partial":
            parts.append(f'<div class="notice">{escape(STATUS_NOTES["partial"])}</div>')
        if status == "failed":
            error = entry.get("error") or "Die Nachfrage ist fehlgeschlagen."
            parts.append(
                f'<div class="notice bad">Nachfrage fehlgeschlagen: {escape(str(error))}</div>'
            )
        if text.strip() and not new_run:
            if structured:
                parts.append(f'<p class="lead">{escape(structured.summary)}</p>')
                parts.append(_findings(parsed, "h3"))
            else:
                problems = "".join(f"<li>{escape(p)}</li>" for p in parsed.problems)
                parts.append(
                    '<div class="notice bad">Die strukturierte Antwort fehlt oder ist fehlerhaft, '
                    f"deshalb steht hier der Rohtext des Agenten.<ul>{problems}</ul></div>"
                )
            if parsed.body:
                parts.append(_md.render(parsed.body))
        parts.append("</section>")
        out.append("".join(parts))
    return "".join(out)


@dataclass(frozen=True)
class ReportInput:
    title: str  # fallback title, used when the result has none
    item: str
    kind: str
    depth: str
    status: str  # completed | partial | failed
    created: str
    result: ParsedResult
    error: str | None = None
    contexts: tuple[str, ...] = ()  # Context names in config order, one subsection each
    attachments: tuple[Attachment, ...] = ()
    notes: tuple[str, ...] = ()  # shown as notices, e.g. "no transcript was available"
    run_id: str = ""  # a Fact-check's id, for its "Zur Recherche machen" form
    promoted_from: str | None = None  # an Investigation made from this Fact-check


def _safe_link(url: str, label: str) -> str:
    if urlparse(url).scheme in ("http", "https"):
        return (
            f'<a class="lk" href="{escape(url, quote=True)}" rel="noopener noreferrer">'
            f"{escape(label)}</a>"
        )
    return f"{escape(label)} ({escape(url)})"


def _citations(citations) -> str:
    if not citations:
        return '<p class="meta">Keine Quellen.</p>'
    tags = []
    for c in citations:
        title = f' title="{escape(c.note, quote=True)}"' if c.note else ""
        if urlparse(c.url).scheme in ("http", "https"):
            tags.append(
                f'<a href="{escape(c.url, quote=True)}" rel="noopener noreferrer"{title}>'
                f"{escape(c.title)}</a>"
            )
        else:
            tags.append(f'<span class="nolink">{escape(c.title)} ({escape(c.url)})</span>')
    return f'<div class="tags">{"".join(tags)}</div>'


_CONFIDENCE = {
    "high": "Hohe Sicherheit",
    "medium": "Mittlere Sicherheit",
    "low": "Niedrige Sicherheit",
}


def _findings(result: ParsedResult, level: str = "h2") -> str:
    structured = result.structured
    if structured is None:
        return ""
    if not structured.findings and structured.claims is not None:
        return ""  # a Fact-check lists claims, not findings
    if not structured.findings:
        none = "Der Agent hat keine Ergebnisse gemeldet."
        return f'<{level}>Ergebnisse</{level}><p class="hint">{none}</p>'
    blocks = []
    for n, f in enumerate(structured.findings, 1):
        detail = f"<p>{escape(f.detail)}</p>" if f.detail else ""
        blocks.append(
            f'<article class="ex"><span class="no">{n}</span><div>'
            f"<h3>{escape(f.claim)}</h3>{detail}"
            f'<p class="meta">{escape(_CONFIDENCE.get(f.confidence, f.confidence))}</p>'
            f"{_citations(f.citations)}</div></article>"
        )
    return f"<{level}>Ergebnisse</{level}>" + "".join(blocks)


def _claims(result: ParsedResult) -> str:
    structured = result.structured
    if structured is None or structured.claims is None:
        return ""
    if not structured.claims:
        return (
            '<h2>Aussagen</h2><p class="hint">Der Agent hat keine prüfbaren Aussagen gefunden.</p>'
        )
    blocks = []
    for c in structured.claims:
        blocks.append(
            f'<article class="cl"><div><h3>{escape(c.claim)}</h3><p>{escape(c.reason)}</p>'
            f"{_citations(c.citations)}</div>{theme.verdict_stamp(c.verdict)}</article>"
        )
    return "<h2>Aussagen</h2>" + "".join(blocks)


def _promote(data: ReportInput) -> str:
    """A plain form, so the saved page needs no script. It posts to the server that serves it."""
    if data.kind != "fact-check" or not data.run_id:
        return ""
    rid = escape(quote(data.run_id, safe=""), quote=True)
    return (
        f'<form class="promote" method="post" action="/runs/{rid}/promote">'
        '<label>Tiefe <select name="depth">'
        '<option value="quick">Schnell</option>'
        '<option value="standard" selected>Standard</option>'
        '<option value="deep">Tief</option></select></label> '
        '<button type="submit">Zur Recherche machen</button></form>'
    )


def _promoted_note(data: ReportInput) -> str:
    if not data.promoted_from:
        return ""
    rid = escape(quote(data.promoted_from, safe=""), quote=True)
    return (
        '<p class="meta">Entstanden aus dem Faktencheck '
        f'<a class="lk" href="/runs/{rid}/">{escape(data.promoted_from)}</a>.</p>'
    )


def _relevance(result: ParsedResult, contexts: tuple[str, ...]) -> str:
    """One subsection per configured Context, in config order. Other names are never shown."""
    if not contexts:
        return ""
    structured = result.structured
    by_name = {r.context: r for r in structured.relevance} if structured else {}
    parts = ["<h2>Bedeutung für deine Arbeit</h2>"]
    for name in contexts:
        entry = by_name.get(name)
        if entry is None and structured is None:
            text = "<p>Nicht verfügbar, das strukturierte Ergebnis ist fehlerhaft.</p>"
        elif entry is None:
            text = "<p>Der Agent hat zu diesem Kontext nichts gemeldet.</p>"
        elif entry.relevant and entry.text:
            text = _md.render(entry.text)
        else:
            text = "<p>Nicht relevant</p>"
        parts.append(f"<h3>{escape(name)}</h3>{text}")
    return parts[0] + f'<div class="note">{"".join(parts[1:])}</div>'


_URL = re.compile(r"https?://[^\s<>\"')\]]+")


def _item_section(item: str, attachments: tuple[Attachment, ...]) -> str:
    parts = ["<h2>Eingabe</h2>"]
    if item.strip():
        parts.append(f"<pre>{escape(item)}</pre>")
    urls = list(dict.fromkeys(u.rstrip(".,;:!?") for u in _URL.findall(item)))
    if urls:
        rows = "".join(f"<li>{_safe_link(u, u)}</li>" for u in urls)
        parts.append(f'<p class="meta">Links</p><ul class="plain">{rows}</ul>')
    if attachments:
        rows = []
        for a in attachments:
            href = escape(quote(a.relative_path), quote=True)
            rows.append(
                f'<li><a class="lk" href="{href}">{escape(a.name)}</a> '
                f'<span class="meta">{a.size:,} Bytes</span></li>'
            )
        parts.append(f'<p class="meta">Anhänge</p><ul class="plain">{"".join(rows)}</ul>')
        images = [a for a in attachments if a.is_image]
        if images:
            thumbs = "".join(
                f'<a href="{escape(quote(a.relative_path), quote=True)}">'
                f'<img src="{escape(quote(a.relative_path), quote=True)}" '
                f'alt="{escape(a.name, quote=True)}" loading="lazy"></a>'
                for a in images
            )
            parts.append(f'<div class="thumbs">{thumbs}</div>')
    return "<section>" + "".join(parts) + "</section>"


def _when(created: str) -> tuple[str, str]:
    """(short date, date and time) in local time, for the tab and the line above the title."""
    try:
        moment = datetime.fromisoformat(created)
    except (TypeError, ValueError):
        return "", escape(str(created))
    moment = (moment if moment.tzinfo else moment.replace(tzinfo=UTC)).astimezone()
    return theme.short_date(moment), theme.long_date(moment)


def render_report(data: ReportInput) -> str:
    structured = data.result.structured
    title = structured.title if structured else data.title
    notices = []
    if data.status in STATUS_NOTES:
        cls = "notice bad" if data.status == "failed" else "notice"
        notices.append(f'<div class="{cls}">{escape(STATUS_NOTES[data.status])}</div>')
    for note in data.notes:
        notices.append(f'<div class="notice">{escape(note)}</div>')
    if data.error:
        notices.append(f'<div class="notice bad">Fehler: {escape(data.error)}</div>')
    if structured is None:
        problems = "".join(f"<li>{escape(p)}</li>" for p in data.result.problems)
        notices.append(
            '<div class="notice bad">Das strukturierte Ergebnis fehlt oder ist fehlerhaft, '
            f"deshalb zeigt dieser Bericht den Rohtext des Agenten.<ul>{problems}</ul></div>"
        )
    summary = f'<p class="lead">{escape(structured.summary)}</p>' if structured else ""
    body = _md.render(data.result.body) if data.result.body else ""
    body_html = f'<h2>Ausarbeitung</h2><div class="wu">{body}</div>' if body else ""
    short, long = _when(data.created)
    kind = theme.KIND_LABELS.get(data.kind, "Recherche")
    meta = f"{long}, Tiefe: {theme.DEPTH_LABELS.get(data.depth, escape(data.depth))}"
    inner = (
        f'<p class="meta">{meta}</p><h1>{escape(title)}</h1>'
        f"{''.join(notices)}{_promoted_note(data)}{summary}{_claims(data.result)}"
        f"{_findings(data.result)}"
        f"{_relevance(data.result, data.contexts)}{body_html}"
        f"{_item_section(data.item, data.attachments)}"
        f"{_promote(data)}"
        f"{FOLLOWUPS_OPEN}{FOLLOWUPS_CLOSE}{FOLLOWUP_BOX}"
    )
    return theme.document(
        title,
        f'<main class="rp">{theme.sheet(f"{kind}, {short}".strip(", "), inner, clip=True)}</main>',
        head=f"{LOOK_MARK}{HEAD_MARK}",
        nav=NAV_MARK,
    )
