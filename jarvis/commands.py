"""Instant commands that need no AI.

match() recognises common sentences and names the skill to run. Patterns cover the
whole sentence, so "what does newsworthy mean" goes to the AI and not to the headlines.
"""
import re
from datetime import datetime, timedelta

from .skills import APPS, SITES

_NUMBERS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
_NUMBERS |= {"a": 1, "an": 1, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60}
_UNIT = {"second": 1 / 60, "minute": 1, "hour": 60}
_IN = r"in (?P<n>half an|\d+(?:\.\d+)?|[a-z]+) (?P<unit>second|minute|hour)s?"
_AT = r"at (?P<h>\d{1,2})(?:[:.](?P<m>\d{2}))? ?(?P<ap>[ap]\.? ?m\.?)?"


def _clean(text: str) -> str:
    text = text.strip().rstrip(".!?").strip()
    text = re.sub(r"^(?:(?:hey|ok|okay|hi) )?jarvis\b[\s,:!.]*", "", text, flags=re.I)
    text = re.sub(r"^(?:please|can you|could you|would you)(?: please)?[\s,]+", "", text, flags=re.I)
    return re.sub(r"[\s,]+please$", "", text, flags=re.I).replace("’", "'")


def _arithmetic(text: str) -> str | None:
    text = re.sub(r"^(?:what(?:'s| is)|calculate|how much is|work out)\s+", "", text)
    text = re.sub(r"(\d+(?:\.\d+)?)\s*(?:%|percent) of\s*(\d+)", r"\1/100*\2", text)
    for words, symbol in ((r"\bplus\b", "+"), (r"\bminus\b", "-"), (r"\btimes\b|\bmultiplied by\b|×|(?<=\d)\s*x\s*(?=\d)", "*"),
                          (r"\bdivided by\b|\bover\b|÷", "/"), (r"\bto the power of\b|\^", "**"), (r"\bsquared\b", "**2")):
        text = re.sub(words, symbol, text)
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    # A date such as 25-12-2026 has no spaces or operator words; demand digits + operator only.
    return text.strip() if re.fullmatch(r"[\d\s.()+\-*/%]*\d[\d\s.()+\-*/%]*", text) and re.search(r"\d\s*[+\-*/%]", text) else None


def _reminder(text: str, now: datetime) -> dict | None:
    for when in (_IN, _AT):
        m = (re.fullmatch(rf"remind me (?:to |about )?(?P<what>.+?) {when}", text, re.I)
             or re.fullmatch(rf"remind me {when} (?:to |about |that )?(?P<what>.+)", text, re.I))
        if not m:
            continue
        if when is _IN:
            word = m["n"].lower()
            n = 0.5 if word == "half an" else _NUMBERS.get(word)
            if n is None:
                if not word[0].isdigit():
                    return None
                n = float(word)
            return {"text": m["what"], "minutes_from_now": n * _UNIT[m["unit"].lower()]}
        hour, minute = int(m["h"]), int(m["m"] or 0)
        if hour > 23 or minute > 59 or (m["ap"] and not 1 <= hour <= 12):
            return None
        if m["ap"]:
            hour = hour % 12 + (12 if m["ap"][0].lower() == "p" else 0)
        elif 1 <= hour <= 12:
            # "at 5" means whichever 5 o'clock comes next.
            def wait(h):
                due = now.replace(hour=h, minute=minute, second=0, microsecond=0)
                return due if due > now else due + timedelta(days=1)
            hour = min((hour % 12, hour % 12 + 12), key=wait)
        return {"text": m["what"], "at_time": f"{hour:02d}:{minute:02d}"}
    return None


def match(text: str, now: datetime | None = None) -> tuple[str, dict] | None:
    """Return (skill name, arguments), or None to let the AI handle it."""
    original = _clean(text)
    t = original.lower()

    if m := re.fullmatch(r"(?:open|launch|start|go to)(?: up)? (?:the )?(.+?)(?: app| website)?", t):
        name = m[1]
        if name in SITES:
            return "open_website", {"site": name}
        if name in APPS:
            return "open_app", {"app": name}
        if re.fullmatch(r"[\w-]+(\.[\w-]+)+", name):
            return "open_website", {"site": name}
        return None
    if m := re.fullmatch(r"play(?: the song| song)?(?: (.+?))?(?: on youtube)?", t):
        if re.search(r"\bgame\b|\bwith me$", t):
            return None
        return "play_music", {"song": m[1] or ""}
    if re.fullmatch(r"(?:(?:what(?:'s| is) |tell me )?the |current )?(?:time|date)(?: is it)?(?: now| today)?"
                    r"|what time is it(?: now)?|what(?:'s| is) today's date|what day is it(?: today)?", t):
        return "get_time", {}
    if m := re.fullmatch(r"(?:what(?:'s| is) |how(?:'s| is) |tell me )?(?:the )?weather(?: like)?(?: today| now)?"
                         r"(?: (?:in|for|at) (.+?))?(?: today| now)?", t):
        return "get_weather", {"city": m[1]} if m[1] else {}
    if m := re.fullmatch(r"(?:tell me |give me |read(?: me)? |what(?:'s| is| are) |show me )?(?:the |today's )?(?:latest |top )?"
                         r"(?:(?P<a>\w+) )?(?:news|headlines)(?: today)?(?: (?:about|on) (?P<b>.+))?", t):
        return "get_news", {"topic": m["b"] or m["a"] or ""}
    if t.startswith("remind me"):
        args = _reminder(original, now or datetime.now())
        return ("set_reminder", args) if args else None
    if re.fullmatch(r"(?:what are |show |list |read )?(?:me )?my reminders", t):
        return "list_reminders", {}
    if m := re.fullmatch(r"(?:take a note|make a note|note down|note|write down)(?: that|:)? (.+)", original, re.I):
        return "add_note", {"text": m[1]}
    if re.fullmatch(r"(?:what are |show |list |read )?(?:me )?my notes", t):
        return "list_notes", {}
    if m := re.fullmatch(r"delete note (?:number )?(\w+)", t):
        n = int(m[1]) if m[1].isdigit() else _NUMBERS.get(m[1])
        return ("delete_note", {"number": n}) if n else None
    if m := re.fullmatch(r"(?:turn )?(?:the )?volume (up|down)|turn (up|down) the volume", t):
        return "control_media", {"action": m[1] or m[2]}
    if re.fullmatch(r"(?:un)?mute(?: the (?:sound|volume))?", t):
        return "control_media", {"action": "mute"}
    if re.fullmatch(r"(?:pause|resume)(?: the)?(?: music| song| video)?", t):
        return "control_media", {"action": "play_pause"}
    if re.fullmatch(r"(?:next|skip)(?: this| the)?(?: song| track)?", t):
        return "control_media", {"action": "next"}
    if re.fullmatch(r"(?:run |give me |show )?(?:a |the )?(?:system|battery) (?:status|report|check|level)", t):
        return "system_status", {}
    if expression := _arithmetic(t):
        return "calculate", {"expression": expression}
    return None
