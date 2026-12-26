"""Notes and reminders, kept in data/jarvis.json so they survive a restart."""
import json
import os
import threading
from datetime import datetime
from pathlib import Path

from . import config
from .visitor import current, local_now


class Store:
    def __init__(self, path: Path | None = None):
        self.path = path or config.DATA_DIR / "jarvis.json"
        self._lock = threading.Lock()
        self._data = {"notes": [], "reminders": []}
        if self.path.exists():
            try:
                self._data.update(json.loads(self.path.read_text(encoding="utf-8")))
            except ValueError:
                # Keep the damaged file for inspection instead of overwriting it.
                self.path.replace(self.path.with_suffix(".damaged.json"))

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def add_note(self, text: str):
        with self._lock:
            self._data["notes"].append({"text": text, "at": local_now().isoformat(timespec="minutes")})
            self._save()

    def notes(self) -> list[dict]:
        with self._lock:
            return list(self._data["notes"])

    def delete_note(self, number: int) -> str | None:
        with self._lock:
            if not 1 <= number <= len(self._data["notes"]):
                return None
            note = self._data["notes"].pop(number - 1)
            self._save()
            return note["text"]

    def add_reminder(self, text: str, due: datetime):
        with self._lock:
            self._data["reminders"].append({"text": text, "due": due.isoformat(timespec="seconds")})
            self._data["reminders"].sort(key=lambda r: r["due"])
            self._save()

    def reminders(self) -> list[dict]:
        with self._lock:
            return list(self._data["reminders"])

    def pop_due(self, now: datetime | None = None) -> list[dict]:
        """Remove and return every reminder whose time has come."""
        cutoff = (now or datetime.now()).isoformat(timespec="seconds")
        with self._lock:
            due = [r for r in self._data["reminders"] if r["due"] <= cutoff]
            if due:
                self._data["reminders"] = [r for r in self._data["reminders"] if r["due"] > cutoff]
                self._save()
            return due


class VisitorStore(Store):
    """Hosted: works on the notes and reminders the visitor's browser sent, and keeps nothing."""
    def __init__(self):
        self._lock = threading.Lock()

    @property
    def _data(self) -> dict:
        return current.get()

    def _save(self):
        pass


store = VisitorStore() if config.CLOUD else Store()
