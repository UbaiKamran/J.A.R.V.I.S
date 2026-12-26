"""Entry point for the hosted version (Vercel). On your own computer, use main.py."""
import os

os.environ["JARVIS_CLOUD"] = "1"  # must be set before Jarvis reads its settings

from jarvis.server import app  # noqa: E402,F401
