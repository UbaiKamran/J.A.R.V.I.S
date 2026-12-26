"""The local web server behind the Jarvis screen.

It can open apps, so it must answer only to its own page. Three guards: it listens on
127.0.0.1 only, refuses unknown Host names, and requires a token made fresh at each start.

Hosted online (config.CLOUD) it can't touch any computer and stores nothing: each visitor's
notes, reminders and chat stay in their own browser and travel with the request.
"""
import re
import secrets
from pathlib import Path
from typing import Literal

import edge_tts
import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import config
from .brain import HISTORY_MESSAGES, Brain
from .skills import SkillError, fetch_weather, system_stats
from .store import store
from .visitor import current

WEB = Path(__file__).parent / "web"
# Hosted servers come and go, so a random token would not match between them. A fixed one still
# makes browsers refuse calls from other sites, and there is no computer here to protect.
TOKEN = "web" if config.CLOUD else secrets.token_urlsafe(32)
MAX_AUDIO_BYTES = 10 * 1024 * 1024
MAX_SAVED = 500  # notes or reminders per visitor

app = FastAPI(title="Jarvis", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["*"] if config.CLOUD else ["127.0.0.1", "localhost"])
app.mount("/static", StaticFiles(directory=WEB), name="static")
brain = Brain()


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; media-src 'self' blob:; frame-ancestors 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


def require_token(x_jarvis_token: str = Header("")):
    if not secrets.compare_digest(x_jarvis_token.encode(), TOKEN.encode()):
        raise HTTPException(403, "Jarvis was restarted. Reload this page.")


guarded = [Depends(require_token)]


class Sentence(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class Note(BaseModel):
    text: str = Field(max_length=4000)
    at: str = Field(max_length=30)


class Reminder(BaseModel):
    text: str = Field(max_length=4000)
    due: str = Field(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$")


class Visitor(BaseModel):
    """What a visitor's browser remembers for them. Used only when hosted."""
    history: list[Message] = Field([], max_length=HISTORY_MESSAGES)
    notes: list[Note] = Field([], max_length=MAX_SAVED)
    reminders: list[Reminder] = Field([], max_length=MAX_SAVED)
    offset: int = Field(0, ge=-840, le=840)  # minutes ahead of UTC


class Question(Sentence):
    visitor: Visitor = Visitor()


@app.get("/")
def home():
    return HTMLResponse((WEB / "index.html").read_text(encoding="utf-8").replace("__TOKEN__", TOKEN))


@app.get("/api/setup", dependencies=guarded)
def setup():
    return {"user": config.USER_NAME, "language": config.SPEECH_LANGUAGE,
            "brains": [p.name for p in brain.providers], "whisper": bool(config.GROQ_API_KEY), "cloud": config.CLOUD}


@app.post("/api/chat", dependencies=guarded)
def chat(question: Question):
    text = question.text.strip()
    if not config.CLOUD:
        return brain.ask(text)
    visitor = {**question.visitor.model_dump(), "open": []}
    current.set(visitor)  # lasts for this request only
    mind = Brain(client=brain.http)
    mind.history = visitor["history"]
    answer = mind.ask(text)
    return {**answer, "open": visitor["open"], "visitor": {
        "history": [{**m, "content": m["content"][:4000]} for m in mind.history],
        "notes": visitor["notes"][-MAX_SAVED:], "reminders": visitor["reminders"][-MAX_SAVED:]}}


@app.get("/api/status", dependencies=guarded)
def status():
    if config.CLOUD:
        raise HTTPException(404)  # the visitor's browser keeps its own reminders
    due = store.pop_due()
    return {**system_stats(), "due": due, "reminders": store.reminders()}


@app.get("/api/weather", dependencies=guarded)
def weather():
    try:
        return fetch_weather(config.HOME_CITY)
    except (SkillError, httpx.HTTPError, KeyError, ValueError):
        raise HTTPException(503, "Weather is unavailable.")


@app.post("/api/speak", dependencies=guarded)
async def speak(sentence: Sentence):
    """Text to speech. If this fails the page falls back to the browser's own voice."""
    text = re.sub(r"https?://\S+", "", re.sub(r"[*_`#]", "", sentence.text))
    try:
        audio = b"".join([part["data"] async for part in edge_tts.Communicate(text, config.VOICE).stream()
                          if part["type"] == "audio"])
    except Exception as e:  # network, blocked service, or an unknown voice name
        print(f"[voice] {type(e).__name__}: {e}")
        raise HTTPException(503, "The voice service is unavailable.")
    return Response(audio, media_type="audio/mpeg")


@app.post("/api/transcribe", dependencies=guarded)
async def transcribe(audio: UploadFile):
    """Speech to text with Whisper, for browsers without built-in speech recognition."""
    if not config.GROQ_API_KEY:
        raise HTTPException(503, "Add GROQ_API_KEY to .env to use speech in this browser.")
    data = await audio.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "That recording is too long.")
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post("https://api.groq.com/openai/v1/audio/transcriptions",
                                  headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"},
                                  files={"file": (audio.filename or "speech.webm", data, audio.content_type or "audio/webm")},
                                  data={"model": "whisper-large-v3-turbo", "language": config.SPEECH_LANGUAGE.split("-")[0]})
            r.raise_for_status()
            return {"text": r.json()["text"].strip()}
    except (httpx.HTTPError, KeyError, ValueError) as e:
        print(f"[whisper] {type(e).__name__}: {e}")
        raise HTTPException(502, "Whisper couldn't transcribe that. Check GROQ_API_KEY in .env.")
