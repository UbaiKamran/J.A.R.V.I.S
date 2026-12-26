import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def sandbox(monkeypatch, tmp_path):
    """No test may open a browser, launch an app, press keys or touch real notes."""
    from jarvis import skills
    from jarvis.store import Store

    opened = []
    monkeypatch.setattr(skills.webbrowser, "open", opened.append)
    monkeypatch.setattr(skills.os, "startfile", opened.append, raising=False)
    monkeypatch.setitem(skills.SKILLS["control_media"], "run", lambda action: f"media {action}")
    fresh = Store(tmp_path / "jarvis.json")
    monkeypatch.setattr(skills, "store", fresh)
    skills.opened, skills.fresh_store = opened, fresh
    return opened
