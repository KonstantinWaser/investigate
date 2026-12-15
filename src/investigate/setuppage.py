"""The setup page: plain HTML forms, no script. Every value shown is escaped.

Each step shows its status and one action. A button that starts a program posts to
`/setup/<action>` and the server answers with a redirect back to `/setup?did=<action>`, so a
reload never repeats it. While a started program is still unfinished the page reloads itself with
a meta refresh (a bounded number of times). The page's CSS is the only inline code, allowed by
hash in `setup_csp`.
"""

from __future__ import annotations

from collections.abc import Sequence
from html import escape

from investigate import theme
from investigate.settingspage import _hash
from investigate.setup import CHROME_URL, CLAUDE_INSTALL_URL, FFMPEG_URL
from investigate.setupweb import MAX_CONTEXT_BYTES, SetupStatus, UploadOutcome
from investigate.webpages import _CSS

REFRESH_SECONDS = 4
MAX_REFRESHES = 30

NOTICES = {
    "claude-login": (
        "Die Anmeldung läuft in einem eigenen Fenster. "
        "Diese Seite aktualisiert sich, wenn sie fertig ist."
    ),
    "browser-login": (
        "Chrome hat sich geöffnet. Melde dich an und schließe dann das Fenster; "
        "danach aktualisiert sich diese Seite."
    ),
    "ffmpeg": (
        "Das Installationsprogramm läuft in einem eigenen Fenster. "
        "Starte Investigate danach neu, damit es ffmpeg findet."
    ),
    "inbox": "Die Einstellungen des Eingangs sind gespeichert.",
    "autostart": "Gespeichert. Der Tray übernimmt es jetzt.",
    "browser-flag": "Gespeichert.",
}

_CSS_EXTRA = ""  # the look in `theme` covers every control on this page


def setup_csp() -> str:
    """No script at all; this page's style by hash; forms post to ourselves; no framing."""
    return (
        f"default-src 'none'; style-src {_hash(_CSS + _CSS_EXTRA)}; font-src data:; "
        "img-src 'self'; manifest-src 'self'; form-action 'self'; frame-ancestors 'none'; "
        "base-uri 'none'"
    )


def _pill(ok: bool, yes: str = "Bereit", no: str = "Zu tun") -> str:
    return f'<span class="pill {"ok" if ok else "todo"}">{escape(yes if ok else no)}</span>'


def _link(url: str, label: str) -> str:
    return f'<a href="{escape(url, quote=True)}" rel="noopener noreferrer">{escape(label)}</a>'


def _button(action: str, label: str, *, fields: str = "") -> str:
    return (
        f'<form method="post" action="/setup/{escape(action, quote=True)}">{fields}'
        f'<button type="submit">{escape(label)}</button></form>'
    )


def _step(title: str, ok: bool, body: str, *, yes: str = "Bereit", no: str = "Zu tun") -> str:
    return f'<section class="step"><h2>{escape(title)} {_pill(ok, yes, no)}</h2>{body}</section>'


def _claude(s: SetupStatus) -> str:
    agent = s.agent
    if not agent.installed:
        body = (
            "<p>Claude Code ist nicht installiert.</p>"
            f"<p>{_link(CLAUDE_INSTALL_URL, 'Offizielle Installationsseite öffnen')}, "
            "installiere es, dann lade diese Seite neu.</p>"
        )
        return _step("Claude Code", False, body, no="Nicht installiert")
    if agent.logged_in is True:
        return _step("Claude Code", True, "<p>Installiert und angemeldet.</p>", yes="Angemeldet")
    if agent.logged_in is False:
        body = (
            "<p>Installiert, aber nicht angemeldet.</p>"
            + _button("claude-login", "Anmelden")
            + '<p class="help">Öffnet das offizielle <code>claude auth login</code> in einem '
            "eigenen Fenster. Wenn du einen API-Schlüssel oder einen Cloud-Anbieter über "
            "Umgebungsvariablen nutzt, kannst du das überspringen.</p>"
        )
        return _step("Claude Code", False, body, no="Nicht angemeldet")
    body = (
        "<p>Installiert. Die Anmeldung ließ sich nicht prüfen "
        f"(<code>claude auth status</code> gab keine Antwort, Exit-Code {agent.code}).</p>"
        + _button("claude-login", "Anmelden")
    )
    return _step("Claude Code", False, body, no="Anmeldung ungeprüft")


def _contexts(s: SetupStatus, outcomes: Sequence[UploadOutcome]) -> str:
    listed = "".join(
        f"<li>{escape(c.name)}: <code>{escape(c.path)}</code></li>" for c in s.contexts
    )
    files = f'<ul class="files">{listed}</ul>' if listed else "<p>Noch keine Kontext-Dateien.</p>"
    results = "".join(
        f'<li class="{"bad" if o.status in ("rejected", "kept") else "ok"}">'
        f"{escape(o.message)}</li>"
        for o in outcomes
    )
    results_html = f'<ul class="files" role="status">{results}</ul>' if results else ""
    form = (
        '<form method="post" action="/setup/contexts" enctype="multipart/form-data">'
        '<input type="file" name="files" multiple accept=".md,.markdown,.txt,text/*" '
        'aria-label="Kontext-Dateien">'
        '<label><input type="checkbox" name="replace"> Vorhandene Dateien ersetzen</label>'
        '<button type="submit">Hochladen</button></form>'
    )
    help_html = (
        '<p class="help">Eine Kontext-Datei ist eine Markdown-Datei darüber, woran du arbeitest. '
        "Berichte setzen ihre Ergebnisse dazu in Beziehung. Die Dateien werden in den "
        f"Ordner contexts des Datenordners kopiert (je bis {MAX_CONTEXT_BYTES // 1024} KB).</p>"
    )
    return _step("Kontext-Dateien", bool(s.contexts), files + results_html + form + help_html)


def _browser(s: SetupStatus) -> str:
    if not s.chrome:
        body = (
            "<p>Google Chrome wurde nicht gefunden.</p>"
            f"<p>{_link(CHROME_URL, 'Chrome herunterladen')}, installiere es "
            "und lade diese Seite neu.</p>"
        )
        return _step("Browserprofil", False, body, no="Chrome fehlt")
    if s.browser_login_running:
        body = "<p>Das Anmeldefenster ist offen. Melde dich an und schließe es dann.</p>"
        return _step("Browserprofil", False, body, no="Anmeldung offen")
    if s.browser_profile_busy and not s.browser_logged_in:
        body = (
            "<p>Das Browserprofil ist in Benutzung (ein Lauf oder ein anderes Fenster). "
            "Versuche es später erneut.</p>"
        )
        return _step("Browserprofil", False, body, no="In Benutzung")
    if not s.browser_logged_in:
        body = (
            "<p>Chrome ist installiert. Melde dich einmal bei YouTube, Instagram und X an, "
            "damit Läufe und Eingänge deine Konten nutzen können.</p>"
            + _button("browser-login", "Bei Seiten anmelden")
        )
        return _step("Browserprofil", False, body, no="Nicht angemeldet")
    body = "<p>Für das Browserprofil ist eine Anmeldung gespeichert.</p>"
    if s.browser_flag:
        body += "<p>Läufe nutzen den angemeldeten Browser.</p>"
    else:
        body += _button(
            "browser-flag",
            "Läufe den angemeldeten Browser nutzen lassen",
            fields=('<input type="hidden" name="browser" value="on">'),
        )
    body += _button("browser-login", "Erneut anmelden")
    return _step("Browserprofil", True, body, yes="Angemeldet")


def _inbox(s: SetupStatus, title: str, field: str, label: str, value: str, help_text: str) -> str:
    other = "collection" if field == "playlist" else "playlist"
    other_value = s.collection if field == "playlist" else s.playlist
    body = (
        '<form method="post" action="/setup/inbox">'
        f'<label>{escape(label)} <input type="text" name="{field}" size="42" '
        f'value="{escape(value, quote=True)}"></label>'
        f'<input type="hidden" name="{other}" value="{escape(other_value, quote=True)}">'
        '<button type="submit">Speichern</button></form>'
        f'<p class="help">{escape(help_text)} Leer schaltet ihn aus.</p>'
    )
    return _step(title, bool(value), body, yes="An", no="Aus")


def _transcription(s: SetupStatus) -> str:
    if s.ffmpeg:
        extra = (
            ""
            if s.whisper
            else '<p class="help">faster-whisper fehlt: <code>uv sync --extra transcribe</code></p>'
        )
        return _step(
            "Transkription", s.whisper, "<p>ffmpeg ist installiert.</p>" + extra, no="Teilweise"
        )
    if s.winget:
        body = (
            "<p>ffmpeg ist nicht installiert. Es dekodiert den Ton von Videos und Reels "
            "für die Transkription.</p>" + _button("ffmpeg", "ffmpeg mit winget installieren")
        )
    else:
        body = (
            "<p>ffmpeg ist nicht installiert und winget wurde nicht gefunden.</p>"
            f"<p>{_link(FFMPEG_URL, 'ffmpeg herunterladen')}</p>"
        )
    return _step("Transkription", False, body + _optional_help(), no="ffmpeg fehlt")


def _optional_help() -> str:
    return (
        '<p class="help">Optional. Ohne sie werden Videos nur anhand von Untertiteln, Titel und '
        "Beschreibung geprüft.</p>"
    )


def _autostart(s: SetupStatus) -> str:
    checked = " checked" if s.start_at_login else ""
    body = (
        '<form method="post" action="/setup/autostart">'
        f'<label><input type="checkbox" name="start_at_login"{checked}> Tray beim Anmelden '
        'starten</label><button type="submit">Speichern</button></form>'
    )
    return _step("Start beim Anmelden", s.start_at_login, body, yes="An", no="Aus")


def _refresh(s: SetupStatus, did: str, tick: int) -> str:
    waiting = {
        "claude-login": s.agent.installed and s.agent.logged_in is not True,
        "browser-login": s.chrome
        and (s.browser_login_running or s.browser_profile_busy or not s.browser_logged_in),
        "ffmpeg": not s.ffmpeg,
    }.get(did, False)
    if not waiting or tick >= MAX_REFRESHES:
        return ""
    target = f"/setup?did={escape(did, quote=True)}&amp;t={tick + 1}"
    return f'<meta http-equiv="refresh" content="{REFRESH_SECONDS};url={target}">'


def setup_page(
    status: SetupStatus,
    *,
    did: str = "",
    tick: int = 0,
    error: str = "",
    outcomes: Sequence[UploadOutcome] = (),
) -> str:
    """`did` names the action just done (its notice is shown); `error` is a page-level message."""
    if error:
        banner = f'<div class="banner bad" role="alert">{escape(error)}</div>'
    elif status.problem:
        banner = f'<div class="banner bad" role="alert">{escape(status.problem)}</div>'
    elif did in NOTICES:
        banner = f'<div class="banner ok" role="status">{escape(NOTICES[did])}</div>'
    else:
        banner = ""
    steps = [_claude(status)]
    if not status.problem:
        steps += [
            _contexts(status, outcomes),
            _browser(status),
            _inbox(
                status,
                "YouTube-Eingang",
                "playlist",
                "Playlist-URL oder -ID",
                status.playlist,
                "Videos, die du dieser Playlist hinzufügst, werden zweimal täglich faktengeprüft.",
            ),
            _inbox(
                status,
                "Instagram-Eingang",
                "collection",
                "Name der Sammlung",
                status.collection,
                "Reels, die du in dieser Sammlung speicherst, werden faktengeprüft. "
                "Braucht die Browser-Anmeldung"
                + ("" if status.playwright else " und `uv sync --extra instagram`")
                + ".",
            ),
            _transcription(status),
            _autostart(status),
        ]
    refresh = _refresh(status, did, tick)
    inner = f"<h1>Einrichtung</h1>{banner}{''.join(steps)}"
    return theme.document(
        "Einrichtung",
        f'<main class="rp">{theme.sheet("Einrichtung", inner)}</main>',
        head=refresh,
        extra_css=_CSS_EXTRA,
        nav=theme.chrome("setup"),
    )
