"""The shared look: overview, capture Depth, nav links, old Runs drawn again, policies.

Intent source: the accepted redesign plan (overview as start page, Quick/Standard/Deep buttons
that preselect capture's Depth, a way back on every page, Reports redrawn at first start,
Verdicts never by color alone, no scripts in Reports, Settings and Setup).
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime

import pytest

from investigate import history, restyle
from investigate.config import Depth
from investigate.followup import write_atomic
from investigate.report import FOLLOWUPS_CLOSE, FOLLOWUPS_OPEN, LOOK_MARK
from investigate.server import HistoryServer
from investigate.service import execute_run
from tests.fakes import GOOD_FACTCHECK, GOOD_RESULT, FakeRunner
from tests.test_server import Client

NOW = datetime(2026, 2, 1, 12, tzinfo=UTC)
ANSWER = {"title": "A", "summary": "Because.", "findings": [], "schema_version": 1}


@pytest.fixture
def client(home):
    srv = HistoryServer(home, FakeRunner(), port=0)
    srv.start()
    yield Client(srv)
    srv.stop()


def _old_run(home, result=GOOD_RESULT, kind="investigation"):
    """A Run as the previous version wrote it: no look marker, entry without overview fields."""
    run = execute_run(
        "topic", Depth.QUICK, home=home, runner=FakeRunner(result), now=NOW, kind=kind
    )
    run.report_path.write_text("<html><body><main>old</main></body></html>", encoding="utf-8")
    (entry,) = history.load_entries(home)
    index = history.index_path(home)
    data = json.loads(index.read_text(encoding="utf-8"))
    for k in ("summary", "findings", "citations"):
        data["runs"][0].pop(k)
    index.write_text(json.dumps(data), encoding="utf-8")
    return run, entry


def test_old_index_entries_load_with_defaults_and_are_filled_from_result_json(home):
    run, _ = _old_run(home)
    (entry,) = history.load_entries(home)
    assert (entry.summary, entry.findings, entry.citations) == ("", 0, 0)
    assert restyle.fill_overview_facts(home) == [run.id]
    (entry,) = history.load_entries(home)
    assert (entry.summary, entry.findings, entry.citations) == ("A short answer.", 1, 1)


def test_a_new_run_lists_its_summary_and_counts(home):
    execute_run("topic", Depth.QUICK, home=home, runner=FakeRunner(), now=NOW)
    (entry,) = history.load_entries(home)
    assert (entry.summary, entry.findings, entry.citations) == ("A short answer.", 1, 1)


def test_an_old_report_is_drawn_again_with_its_followups_and_the_markers(home):
    run, _ = _old_run(home)
    (run.folder / "followups.json").write_text(
        json.dumps(
            {
                "followups": [
                    {
                        "asked": "2026-02-02",
                        "question": "Why?",
                        "status": "completed",
                        "text": "Body.\n\n```json\n"
                        + json.dumps(
                            {
                                "title": "A",
                                "summary": "Because.",
                                "findings": [],
                                "schema_version": 1,
                            }
                        )
                        + "\n```",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    assert restyle.redraw_reports(home) == [run.id]
    html = run.report_path.read_text(encoding="utf-8")
    assert LOOK_MARK in html and "The thing exists." in html
    between = html[html.index(FOLLOWUPS_OPEN) : html.index(FOLLOWUPS_CLOSE)]
    assert "Why?" in between and "Because." in between
    assert restyle.redraw_reports(home) == []  # drawn once


def test_a_run_without_valid_data_keeps_its_old_report(home):
    run, _ = _old_run(home)
    (run.folder / "result.md").write_text("no json block here", encoding="utf-8")
    assert restyle.redraw_reports(home) == []
    assert "old" in run.report_path.read_text(encoding="utf-8")


def test_the_server_redraws_old_reports_when_it_starts(home):
    run, _ = _old_run(home)
    srv = HistoryServer(home, FakeRunner(), port=0)
    srv.start()
    srv.stop()
    assert LOOK_MARK in run.report_path.read_text(encoding="utf-8")


def test_capture_preselects_the_depth_from_the_query(client):
    for depth in ("quick", "standard", "deep"):
        page = client.get(f"/capture?depth={depth}")[2].decode()
        assert re.search(rf'<option value="{depth}" selected>', page)
    page = client.get("/capture?depth=bogus")[2].decode()
    assert '<option value="standard" selected>' in page


def test_the_overview_links_to_capture_at_each_depth(client):
    page = client.get("/")[2].decode()
    for depth in ("quick", "standard", "deep"):
        assert f'href="/capture?depth={depth}"' in page
    assert "Noch keine Läufe" in page


@pytest.mark.parametrize("path", ["/", "/capture", "/settings", "/setup"])
def test_every_page_has_new_investigation_and_the_way_back(client, path):
    page = client.get(path)[2].decode()
    assert 'href="/capture"' in page and "Neue Recherche" in page
    assert re.search(r'<a class="n" href="/"[^>]*>Übersicht</a>', page)
    assert 'href="/settings"' in page and 'href="/setup"' in page


def test_a_served_report_has_the_header_and_no_script(home, client):
    run = execute_run("topic", Depth.QUICK, home=home, runner=FakeRunner(), now=NOW)
    status, headers, body = client.get(f"/runs/{run.id}/")
    page = body.decode()
    assert status == 200
    assert 'href="/capture"' in page and "Übersicht</a>" in page
    assert "<script" not in page
    assert "font-src data:" in headers["Content-Security-Policy"]
    assert "script-src" not in headers["Content-Security-Policy"]
    assert "investigate:nav" not in page
    # The file on disk stays plain: no header links, no dead form.
    assert 'href="/capture"' not in run.report_path.read_text(encoding="utf-8")


def test_settings_setup_and_capture_allow_embedded_fonts_and_only_their_own_script(client):
    for path in ("/settings", "/setup", "/capture"):
        policy = client.get(path)[1]["Content-Security-Policy"]
        assert "font-src data:" in policy
    assert "script-src" not in client.get("/settings")[1]["Content-Security-Policy"]
    assert "script-src" not in client.get("/setup")[1]["Content-Security-Policy"]


def test_failed_and_partial_runs_are_marked_in_the_overview(home, client):
    execute_run("a", Depth.QUICK, home=home, runner=FakeRunner(ok=False, error="boom"), now=NOW)
    execute_run("b", Depth.QUICK, home=home, runner=FakeRunner(timed_out=True), now=NOW)
    page = client.get("/")[2].decode()
    assert 'class="st failed">Fehlgeschlagen' in page and 'class="st partial">Teilweise' in page


def test_fact_check_verdicts_show_an_icon_and_a_word(home, client):
    execute_run(
        "claim", Depth.QUICK, home=home, runner=FakeRunner(GOOD_FACTCHECK), kind="fact-check"
    )
    page = client.get("/")[2].decode()
    assert re.search(r'class="v-confirmed"><svg[^>]*>.*?</svg>1 Bestätigt', page)


def test_the_look_has_no_network_resources():
    from investigate import theme

    css = theme.style()
    assert "@import" not in css
    assert set(re.findall(r"url\(([^)]{0,20})", css)) == {"data:font/woff2;base64,"[:20]}


def test_atomic_write_replaces_the_file(tmp_path):
    tmp_path = tmp_path / "d"
    tmp_path.mkdir()
    f = tmp_path / "x.html"
    f.write_text("old", encoding="utf-8")
    write_atomic(f, "new")
    assert f.read_text(encoding="utf-8") == "new"
    assert [p.name for p in tmp_path.iterdir()] == ["x.html"]
