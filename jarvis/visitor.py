"""The person a hosted request belongs to.

On your own computer there is one user and this stays empty. Online, many people share one
server, so each request brings its own notes, reminders and chat, and takes them away again.
"""
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone

current: ContextVar[dict | None] = ContextVar("visitor", default=None)


def local_now() -> datetime:
    """The time on the user's clock. A hosted server runs on UTC."""
    visitor = current.get()
    if visitor is None:
        return datetime.now()
    return datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=visitor["offset"])
