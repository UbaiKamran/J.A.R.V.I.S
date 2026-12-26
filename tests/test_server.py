from fastapi.testclient import TestClient

from jarvis import server

page = TestClient(server.app, base_url="http://localhost")
AUTH = {"X-Jarvis-Token": server.TOKEN}


def test_page_carries_the_token():
    r = page.get("/")
    assert server.TOKEN in r.text and "default-src 'self'" in r.headers["content-security-policy"]


def test_other_websites_cannot_control_jarvis(sandbox):
    assert page.post("/api/chat", json={"text": "open youtube"}).status_code == 403
    assert page.post("/api/chat", json={"text": "open youtube"}, headers={"X-Jarvis-Token": "guess"}).status_code == 403
    assert page.get("/", headers={"Host": "evil.example"}).status_code == 400
    assert sandbox == []


def test_chat_and_status(sandbox):
    r = page.post("/api/chat", json={"text": "open youtube"}, headers=AUTH).json()
    assert r["reply"] == "Opening YouTube."
    assert sandbox == ["https://www.youtube.com"]
    assert 0 <= page.get("/api/status", headers=AUTH).json()["memory"] <= 100


def test_empty_and_huge_messages_are_refused():
    assert page.post("/api/chat", json={"text": ""}, headers=AUTH).status_code == 422
    assert page.post("/api/chat", json={"text": "x" * 5000}, headers=AUTH).status_code == 422
