import json

import httpx

from jarvis.brain import Brain
from jarvis.config import Provider

A = Provider("Alpha", "https://a.test/v1", "key-a", "model-a", "low")
B = Provider("Beta", "https://b.test/v1", "key-b", "model-b")


def say(text):
    return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": text}}]})


def call(name, args, **extra):
    return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
        {"id": "c1", "type": "function", "function": {"name": name, "arguments": args}, **extra}]}}]})


def make(handler, providers=(A, B)):
    seen = []

    def record(request):
        seen.append((request.url.host, json.loads(request.content), request.headers["authorization"]))
        return handler(request, len(seen))
    return Brain(list(providers), httpx.Client(transport=httpx.MockTransport(record))), seen


def test_key_is_sent_as_a_bearer_token():  # version 1 left out "Bearer"
    brain, seen = make(lambda r, n: say("Hello."))
    assert brain.ask("who are you")["reply"] == "Hello."
    assert seen[0][2] == "Bearer key-a"


def test_remembers_the_conversation():
    brain, seen = make(lambda r, n: say(f"answer {n}"))
    brain.ask("who is Alan Turing")
    brain.ask("where was he born")
    assert [m["content"] for m in seen[1][1]["messages"][1:]] == ["who is Alan Turing", "answer 1", "where was he born"]


def test_uses_a_skill_then_answers_and_returns_the_signature():
    brain, seen = make(lambda r, n: call("calculate", '{"expression": "6*7"}', extra_content={"google": {"thought_signature": "s"}})
                       if n == 1 else say("Forty-two."))
    result = brain.ask("work out six sevens for me")
    assert result["reply"] == "Forty-two." and result["actions"] == [{"skill": "calculate", "ok": True}]
    sent = seen[1][1]["messages"]
    assert sent[-1]["content"] == "The answer is 42."
    assert sent[-2]["tool_calls"][0]["extra_content"]["google"]["thought_signature"] == "s"


def test_backup_takes_over_and_limited_service_rests():
    brain, seen = make(lambda r, n: httpx.Response(429, headers={"retry-after": "30"}) if r.url.host == "a.test" else say("Backup here."))
    assert brain.ask("who are you")["source"] == "Beta"
    brain.ask("tell me a joke")
    assert [host for host, *_ in seen] == ["a.test", "b.test", "b.test"]


def test_backup_does_not_repeat_an_action(sandbox):
    def handler(request, n):
        if n == 1:
            return call("open_website", '{"site": "github"}')
        return httpx.Response(500) if request.url.host == "a.test" else say("GitHub is open.")
    brain, seen = make(handler)
    assert brain.ask("I'd like to see my code")["reply"] == "GitHub is open."
    assert sandbox == ["https://github.com"]
    assert "Opening GitHub." in seen[-1][1]["messages"][0]["content"]


def test_bad_key_and_bad_tool_arguments_are_explained():
    brain, _ = make(lambda r, n: httpx.Response(401), [A])
    assert "rejected the API key" in brain.ask("who are you")["reply"]
    assert brain.history == []
    brain, seen = make(lambda r, n: call("calculate", "{oops") if n == 1 else say("Sorry."), [A])
    assert brain.ask("hmm")["reply"] == "Sorry."


def test_endless_tool_use_is_cut_off():
    brain, seen = make(lambda r, n: call("get_time", "{}"), [A])
    assert "got stuck" in brain.ask("loop forever")["reply"]
    assert len(seen) == 6


def test_works_without_any_key():
    brain, _ = make(lambda r, n: say("unused"), [])
    assert brain.ask("what is 2 plus 2")["reply"] == "The answer is 4."
    assert "GEMINI_API_KEY" in brain.ask("what is love")["reply"]
