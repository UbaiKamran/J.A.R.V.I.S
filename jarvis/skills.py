"""Everything Jarvis can *do*. Each @skill is usable by the AI and by commands.py.

A skill returns one plain sentence or two, because the result may be spoken aloud.
"""
import ast
import ctypes
import inspect
import operator
import os
import re
import sys
import time
import webbrowser
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from urllib.parse import quote, quote_plus, urlparse

import httpx
import psutil

from . import config
from .music import FAVOURITES
from .store import store
from .visitor import current, local_now

SKILLS: dict[str, dict] = {}
http = httpx.Client(timeout=10, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (Jarvis assistant)"})


class SkillError(Exception):
    """A failure with a message that is fit to be read to the user."""


def skill(description: str, **params: str):
    """Register a function. `params` describes its arguments for the AI."""
    types = {str: "string", int: "integer", float: "number"}

    def register(fn):
        signature = inspect.signature(fn).parameters
        SKILLS[fn.__name__] = {
            "run": fn,
            "schema": {"type": "function", "function": {
                "name": fn.__name__,
                "description": description,
                "parameters": {
                    "type": "object",
                    "properties": {n: {"type": types[signature[n].annotation], "description": d}
                                   for n, d in params.items()},
                    "required": [n for n in params if signature[n].default is inspect.Parameter.empty],
                },
            }},
        }
        return fn
    return register


def run_skill(name: str, args: dict) -> tuple[bool, str]:
    """Run a skill. Never raises: returns (worked, sentence)."""
    if config.CLOUD and name in LOCAL_ONLY:
        return False, "I can only do that when I'm running on your own computer."
    if name not in SKILLS:
        return False, f"There is no skill called {name}."
    try:
        return True, SKILLS[name]["run"](**args)
    except SkillError as e:
        return False, str(e)
    except httpx.HTTPError:
        return False, "I couldn't reach the internet service for that."
    except (TypeError, ValueError) as e:
        return False, f"That request didn't make sense to {name}: {e}"
    except Exception as e:  # one broken skill must not take the assistant down
        print(f"[skill {name}] {type(e).__name__}: {e}", file=sys.stderr)
        return False, f"Something went wrong while running {name.replace('_', ' ')}."


# ---------- time and maths ----------

@skill("Get the current local date and time.")
def get_time() -> str:
    now = local_now()
    return f"It's {now:%I:%M %p} on {now:%A}, {now.day} {now:%B %Y}.".replace("It's 0", "It's ")


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
        ast.USub: operator.neg, ast.UAdd: operator.pos}


def _evaluate(node):
    """Walk the syntax tree by hand; eval() would let a sentence run any code."""
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left, right = _evaluate(node.left), _evaluate(node.right)
        if isinstance(node.op, ast.Pow) and (abs(right) > 200 or abs(left) > 1e6):
            raise SkillError("That power is too large for me to work out.")
        return _OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_evaluate(node.operand))
    raise SkillError("I can only calculate with numbers and + - * / % **.")


@skill("Calculate arithmetic exactly.", expression="Python-style arithmetic, e.g. (3+4)*2**5")
def calculate(expression: str) -> str:
    if len(expression) > 200:
        raise SkillError("That sum is too long for me.")
    try:
        value = _evaluate(ast.parse(expression, mode="eval").body)
    except SyntaxError:
        raise SkillError("I couldn't read that sum.")
    except ZeroDivisionError:
        raise SkillError("That divides by zero, so there is no answer.")
    except OverflowError:
        raise SkillError("That answer is too large for me to work out.")
    if isinstance(value, complex):
        raise SkillError("That has no real-number answer.")
    if isinstance(value, float):
        value = int(value) if value.is_integer() and abs(value) < 1e15 else round(value, 6)
    return f"The answer is {value:,}."


# ---------- information ----------

_WEATHER = {0: "clear skies", 1: "mostly clear skies", 2: "some cloud", 3: "overcast skies", 45: "fog", 48: "freezing fog",
            51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 56: "freezing drizzle", 57: "freezing drizzle",
            61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain", 67: "freezing rain",
            71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains", 80: "light showers", 81: "showers",
            82: "violent showers", 85: "snow showers", 86: "heavy snow showers",
            95: "thunderstorms", 96: "thunderstorms with hail", 99: "thunderstorms with hail"}
_weather_cache: dict[str, tuple[float, dict]] = {}


def fetch_weather(city: str) -> dict:
    key = city.lower()
    if key in _weather_cache and time.time() - _weather_cache[key][0] < 900:
        return _weather_cache[key][1]
    places = http.get("https://geocoding-api.open-meteo.com/v1/search",
                      params={"name": city, "count": 1}).raise_for_status().json().get("results")
    if not places:
        raise SkillError(f"I couldn't find a place called {city}.")
    place = places[0]
    data = http.get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": place["latitude"], "longitude": place["longitude"], "timezone": "auto", "forecast_days": 2,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
    }).raise_for_status().json()
    now, day = data["current"], data["daily"]

    def forecast(i):
        return {"high": round(day["temperature_2m_max"][i]), "low": round(day["temperature_2m_min"][i]),
                "rain": day["precipitation_probability_max"][i] or 0,
                "sky": _WEATHER.get(day["weather_code"][i], "mixed weather")}

    result = {"city": place["name"], "temp": round(now["temperature_2m"]), "feels": round(now["apparent_temperature"]),
              "humidity": now["relative_humidity_2m"], "sky": _WEATHER.get(now["weather_code"], "mixed weather"),
              "today": forecast(0), "tomorrow": forecast(1)}
    _weather_cache[key] = (time.time(), result)
    return result


@skill("Get current weather plus today's and tomorrow's forecast.", city="City name. Omit for the user's home city.")
def get_weather(city: str = "") -> str:
    w = fetch_weather(city or config.HOME_CITY)
    a, b = w["today"], w["tomorrow"]
    return (f"It's {w['temp']} degrees in {w['city']} with {w['sky']}, and feels like {w['feels']}. "
            f"Today's high is {a['high']} with a {a['rain']} percent chance of rain. "
            f"Tomorrow: {b['sky']}, {b['low']} to {b['high']} degrees.")


_FEEDS = {"": "world", "world": "world", "technology": "technology", "tech": "technology", "business": "business",
          "science": "science_and_environment", "health": "health", "entertainment": "entertainment_and_arts"}


@skill("Get today's top news headlines, optionally on one topic.", topic="Topic such as technology or cricket. Omit for world news.")
def get_news(topic: str = "") -> str:
    topic = topic.strip().lower()
    if topic in _FEEDS:
        url = f"https://feeds.bbci.co.uk/news/{_FEEDS[topic]}/rss.xml"
    else:
        url = f"https://news.google.com/rss/search?q={quote_plus(topic)}&hl=en"
    try:
        items = ET.fromstring(http.get(url).raise_for_status().content).iter("item")
    except ET.ParseError:
        raise SkillError("The news service sent something I couldn't read.")
    titles = [t for item in items if (t := (item.findtext("title") or "").strip())][:4]
    if not titles:
        raise SkillError(f"I couldn't find any news about {topic}.")
    return "Here are the headlines. " + " ".join(f"{t.rstrip('.')}." for t in titles)


@skill("Search the web for current facts, people, prices, scores or anything you are unsure about.", query="Search terms")
def web_search(query: str) -> str:
    from ddgs import DDGS  # imported here because it is slow to load
    try:
        results = DDGS(timeout=8).text(query, max_results=4, backend="yahoo,bing")
    except Exception:
        results = []
    if results:
        return "\n".join(f"{r['title']}: {r['body'][:300]} ({r['href']})" for r in results)
    found = http.get("https://en.wikipedia.org/w/api.php", params={
        "action": "query", "list": "search", "srsearch": query, "srlimit": 1, "format": "json",
    }).raise_for_status().json()["query"]["search"]
    if not found:
        raise SkillError(f"I couldn't find anything about {query}.")
    page = http.get(f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(found[0]['title'], safe='')}")
    return f"From Wikipedia: {page.raise_for_status().json()['extract'][:900]}"


# ---------- the computer ----------

SITES = {"google": "https://www.google.com", "youtube": "https://www.youtube.com", "facebook": "https://www.facebook.com",
         "github": "https://github.com", "gmail": "https://mail.google.com", "instagram": "https://www.instagram.com",
         "linkedin": "https://www.linkedin.com", "whatsapp": "https://web.whatsapp.com", "chatgpt": "https://chatgpt.com",
         "twitter": "https://x.com", "x": "https://x.com", "reddit": "https://www.reddit.com", "wikipedia": "https://www.wikipedia.org",
         "netflix": "https://www.netflix.com", "amazon": "https://www.amazon.com", "stack overflow": "https://stackoverflow.com",
         "google maps": "https://maps.google.com", "maps": "https://maps.google.com"}
_SITE_LABELS = {"youtube": "YouTube", "github": "GitHub", "linkedin": "LinkedIn", "whatsapp": "WhatsApp", "chatgpt": "ChatGPT"}

# Only these can be launched. The AI picks a name from this list, never a command line.
APPS = {"notepad": "notepad.exe", "calculator": "calc.exe", "paint": "mspaint.exe", "file explorer": "explorer.exe",
        "explorer": "explorer.exe", "task manager": "taskmgr.exe", "settings": "ms-settings:", "camera": "microsoft.windows.camera:",
        "chrome": "chrome.exe", "edge": "msedge.exe", "word": "winword.exe", "excel": "excel.exe", "powerpoint": "powerpnt.exe",
        "spotify": "spotify:", "vs code": "vscode:", "visual studio code": "vscode:"}


def open_page(url: str):
    """Open a page here, or online, ask the visitor's browser to open it."""
    visitor = current.get()
    webbrowser.open(url) if visitor is None else visitor["open"].append(url)


@skill("Open a website in the user's browser.", site="Site name such as youtube, or a full address")
def open_website(site: str) -> str:
    name = site.strip().lower()
    if name in SITES:
        url, label = SITES[name], _SITE_LABELS.get(name, name.title())
    else:
        url = site.strip() if "://" in site else f"https://{site.strip()}"
        parts = urlparse(url)
        if parts.scheme not in ("http", "https") or not re.fullmatch(r"[\w-]+(\.[\w-]+)+", parts.hostname or ""):
            raise SkillError(f"{site} isn't a web address I can open.")
        label = parts.hostname.removeprefix("www.")
    open_page(url)
    return f"Opening {label}."


@skill("Open an app on this computer. Available: " + ", ".join(APPS) + ".", app="App name from the list")
def open_app(app: str) -> str:
    target = APPS.get(app.strip().lower())
    if not target:
        raise SkillError(f"{app} isn't on my list of apps. You can add it in skills.py.")
    if sys.platform != "win32":
        raise SkillError("I can only open apps on Windows.")
    try:
        os.startfile(target)
    except OSError:
        raise SkillError(f"{app.title()} doesn't seem to be installed.")
    return f"Opening {app}."


@skill("Play a song or video on YouTube.", song="Song title, ideally with the artist")
def play_music(song: str) -> str:
    song = song.strip()
    if not song:
        raise SkillError("Which song should I play?")
    if song.lower() in FAVOURITES:
        open_page(FAVOURITES[song.lower()])
        return f"Playing {song}."
    search = f"https://www.youtube.com/results?search_query={quote_plus(song)}"
    try:
        match = re.search(r'"videoId":"([\w-]{11})"', http.get(search, headers={"Accept-Language": "en"}).text)
    except httpx.HTTPError:
        match = None
    if match:
        open_page(f"https://www.youtube.com/watch?v={match[1]}")
        return f"Playing {song} on YouTube."
    open_page(search)
    return f"Here is what YouTube has for {song}."


_MEDIA_KEYS = {"up": (0xAF, 5, "Volume up."), "down": (0xAE, 5, "Volume down."), "mute": (0xAD, 1, "Mute switched."),
               "play_pause": (0xB3, 1, "Done."), "next": (0xB0, 1, "Next track."), "previous": (0xB1, 1, "Previous track.")}


@skill("Control sound and media playback.", action="One of: up, down, mute, play_pause, next, previous")
def control_media(action: str) -> str:
    if action not in _MEDIA_KEYS:
        raise SkillError("I can turn the volume up or down, mute, pause, or change track.")
    if sys.platform != "win32":
        raise SkillError("I can only control the volume on Windows.")
    key, presses, reply = _MEDIA_KEYS[action]
    for _ in range(presses):
        ctypes.windll.user32.keybd_event(key, 0, 0, 0)
        ctypes.windll.user32.keybd_event(key, 0, 2, 0)
    return reply


def system_stats() -> dict:
    battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    return {"cpu": round(psutil.cpu_percent(None)), "memory": round(psutil.virtual_memory().percent),
            "battery": round(battery.percent) if battery else None,
            "charging": bool(battery and battery.power_plugged)}


@skill("Report processor, memory, disk and battery levels.")
def system_status() -> str:
    s = system_stats()
    disk = round(psutil.disk_usage(os.path.abspath(os.sep)).percent)
    text = f"Processor at {s['cpu']} percent, memory at {s['memory']} percent, and the disk is {disk} percent full."
    if s["battery"] is not None:
        text += f" Battery at {s['battery']} percent{' and charging' if s['charging'] else ''}."
    return text


# ---------- memory ----------

@skill("Save a note for the user.", text="What to write down")
def add_note(text: str) -> str:
    if not text.strip():
        raise SkillError("What should the note say?")
    store.add_note(text.strip())
    return f"Noted: {text.strip()}."


@skill("Read the user's saved notes, numbered.")
def list_notes() -> str:
    notes = store.notes()
    if not notes:
        return "You have no notes yet."
    return f"You have {len(notes)} note{'s' * (len(notes) != 1)}. " + " ".join(
        f"{i}: {n['text'].rstrip('.')}." for i, n in enumerate(notes, 1))


@skill("Delete one saved note.", number="The note's number, as given by list_notes")
def delete_note(number: int) -> str:
    text = store.delete_note(int(number))
    if text is None:
        raise SkillError(f"There is no note number {number}.")
    return f"Deleted the note: {text}."


@skill("Set a reminder. Give either minutes_from_now or at_time.", text="What to remind the user about",
       minutes_from_now="Minutes from now", at_time="24-hour local time HH:MM; the next time the clock shows it")
def set_reminder(text: str, minutes_from_now: float = 0, at_time: str = "") -> str:
    now = local_now()
    if at_time:
        clock = datetime.strptime(at_time.strip(), "%H:%M")
        due = now.replace(hour=clock.hour, minute=clock.minute, second=0, microsecond=0)
        if due <= now:
            due += timedelta(days=1)
    elif 0 < float(minutes_from_now) <= 525600:
        due = now + timedelta(minutes=float(minutes_from_now))
    else:
        raise SkillError("When should I remind you?")
    store.add_reminder(text.strip(), due)
    day = "" if due.date() == now.date() else " tomorrow" if due.date() == (now + timedelta(days=1)).date() else f" on {due:%d %B}"
    return f"I'll remind you to {text.strip()} at {due:%I:%M %p}{day}.".replace(" at 0", " at ")


@skill("List upcoming reminders.")
def list_reminders() -> str:
    items = store.reminders()
    if not items:
        return "You have no reminders set."
    return "Coming up: " + " ".join(f"{r['text']}, at {datetime.fromisoformat(r['due']):%I:%M %p on %A}." for r in items)


# ---------- hosted version ----------

LOCAL_ONLY = ("open_app", "control_media", "system_status")
if config.CLOUD:
    for _name in LOCAL_ONLY:
        del SKILLS[_name]  # so the AI is never offered them
