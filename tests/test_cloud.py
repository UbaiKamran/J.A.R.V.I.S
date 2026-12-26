"""The hosted version, in its own process because the mode is fixed when Jarvis starts."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = """
import json
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app import app
from jarvis import brain, skills
skills.webbrowser.open = lambda url: 1 / 0  # the server must never open anything itself
page = TestClient(app, base_url="https://jarvis.example")

def say(text, **visitor):
    return page.post("/api/chat", json={"text": text, "visitor": visitor}, headers={"X-Jarvis-Token": "web"}).json()

def note(i):
    return say(f"take a note that I am visitor {i}")["visitor"]["notes"]

with ThreadPoolExecutor(8) as pool:
    crowd = list(pool.map(note, range(40)))
first = say("take a note that milk is out")
print(json.dumps({
    "home": page.get("/").status_code, "no_token": page.post("/api/chat", json={"text": "hi"}).status_code,
    "crowd": crowd, "again": say("my notes", **first["visitor"])["reply"], "stranger": say("my notes")["reply"],
    "site": say("open youtube"), "app": say("open notepad")["reply"],
    "times": [say("what time is it", offset=o)["reply"] for o in (0, 300)],
    "reminder": say("remind me to stretch in 10 minutes", offset=300)["visitor"]["reminders"],
    "history": len(first["visitor"]["history"]), "tools": list(skills.SKILLS),
}))
"""


def test_hosted_version_keeps_visitors_apart(tmp_path):
    env = {**os.environ, "GEMINI_API_KEY": " ", "GROQ_API_KEY": " ", "OPENROUTER_API_KEY": " ", "PYTHONPATH": str(ROOT)}
    done = subprocess.run([sys.executable, "-c", SCRIPT], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    r = json.loads(done.stdout)
    assert (r["home"], r["no_token"]) == (200, 403)
    assert [[n["text"] for n in notes] for notes in r["crowd"]] == [[f"I am visitor {i}"] for i in range(40)]
    assert "milk is out" in r["again"] and r["stranger"] == "You have no notes yet."
    assert r["site"]["open"] == ["https://www.youtube.com"]
    assert "your own computer" in r["app"] and "open_app" not in r["tools"]
    assert r["times"][0] != r["times"][1]
    assert r["reminder"][0]["text"] == "stretch" and r["history"] == 2
    assert not (ROOT / "data").exists() or "visitor" not in "".join(p.read_text(encoding="utf-8") for p in (ROOT / "data").glob("*.json"))
