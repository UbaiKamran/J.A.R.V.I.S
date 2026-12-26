from datetime import datetime, timedelta

import httpx
import pytest

from jarvis import skills
from jarvis.skills import run_skill
from jarvis.store import Store


@pytest.mark.parametrize("expression, answer", [("2+3*4", "14"), ("10/4", "2.5"), ("2**10", "1,024"), ("0.1+0.2", "0.3")])
def test_calculate(expression, answer):
    assert run_skill("calculate", {"expression": expression}) == (True, f"The answer is {answer}.")


@pytest.mark.parametrize("bad", ["__import__('os').system('dir')", "9**9**9**9", "1/0", "2+", "(-8)**0.5", "'a'*9", "((200.0**200)**1)*(200.0**200)"])
def test_calculate_refuses_code_and_impossible_sums(bad):
    ok, _ = run_skill("calculate", {"expression": bad})
    assert not ok


@pytest.mark.parametrize("site", ["file:///C:/Windows", "javascript:alert(1)", "not a site", "calc.exe & del *", ""])
def test_only_real_web_addresses_open(site, sandbox):
    assert not run_skill("open_website", {"site": site})[0]
    assert sandbox == []


def test_only_listed_apps_open(sandbox):
    assert not run_skill("open_app", {"app": "powershell -c evil"})[0]
    assert sandbox == []


def test_favourite_song_and_missing_song(sandbox):
    assert run_skill("play_music", {"song": "Arabic Song"})[0]
    assert "e0EtJD0icVQ" in sandbox[0]
    assert run_skill("play_music", {"song": ""}) == (False, "Which song should I play?")


def test_song_falls_back_to_search_page_when_lookup_fails(sandbox, monkeypatch):
    monkeypatch.setattr(skills, "http", httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))))
    assert run_skill("play_music", {"song": "thunder"})[0]
    assert sandbox == ["https://www.youtube.com/results?search_query=thunder"]


def test_network_failure_is_a_sentence_not_a_crash(monkeypatch):
    def offline(request):
        raise httpx.ConnectError("offline")
    monkeypatch.setattr(skills, "http", httpx.Client(transport=httpx.MockTransport(offline)))
    assert run_skill("get_news", {}) == (False, "I couldn't reach the internet service for that.")


def test_reminders_survive_restart_and_fire_once():
    assert run_skill("set_reminder", {"text": "stretch", "minutes_from_now": 5})[0]
    reopened = Store(skills.fresh_store.path)
    assert reopened.pop_due() == []
    later = datetime.now() + timedelta(minutes=6)
    assert [r["text"] for r in reopened.pop_due(later)] == ["stretch"]
    assert reopened.pop_due(later) == []


def test_notes_can_be_added_read_and_deleted():
    run_skill("add_note", {"text": "buy milk"})
    assert "1: buy milk." in run_skill("list_notes", {})[1]
    assert not run_skill("delete_note", {"number": 9})[0]
    assert run_skill("delete_note", {"number": 1})[0]
    assert run_skill("list_notes", {})[1] == "You have no notes yet."


def test_damaged_data_file_is_kept(tmp_path):
    path = tmp_path / "x.json"
    path.write_text("{broken")
    assert Store(path).notes() == []
    assert (tmp_path / "x.damaged.json").read_text() == "{broken"
