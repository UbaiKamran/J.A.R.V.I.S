"""Start Jarvis.

python main.py           open the Jarvis screen in your browser
python main.py --text    chat in the terminal instead
python main.py --check   test every API key and service, then exit
"""
import argparse
import socket
import sys
import threading
import webbrowser
from concurrent.futures import ThreadPoolExecutor

from jarvis import config


def run_check() -> int:
    from jarvis.brain import Brain
    from jarvis.skills import run_skill

    brain = Brain()
    jobs = {f"{p.name} ({p.model})": (lambda p=p: brain.check(p)) for p in config.PROVIDERS}
    for label, skill, args in (("Weather", "get_weather", {}), ("News", "get_news", {}), ("Web search", "web_search", {"query": "Alan Turing"})):
        jobs[label] = lambda s=skill, a=args: "" if (r := run_skill(s, a))[0] else r[1]

    print("\nAPI keys")
    for p in config.ALL_PROVIDERS:
        if not p.key:
            print(f"  --    {p.name}: no key in .env")
    with ThreadPoolExecutor() as pool:
        results = dict(zip(jobs, pool.map(lambda job: job(), jobs.values())))
    for label, problem in results.items():
        print(f"  {'FAIL' if problem else 'OK  '}  {label}{': ' + problem if problem else ''}")
    if not config.PROVIDERS:
        print("\nAdd GEMINI_API_KEY to .env to switch on the AI. Instant commands work without it.")
    return int(any(results.values()))


def run_text():
    from jarvis.brain import Brain

    brain = Brain()
    print('Jarvis is ready. Type "exit" to leave.')
    while True:
        try:
            text = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in ("exit", "quit", "bye"):
            break
        if text:
            print("Jarvis:", brain.ask(text)["reply"])


def run_screen(open_browser: bool):
    import uvicorn

    url = f"http://localhost:{config.PORT}"
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", config.PORT)) == 0:
            sys.exit(f"Port {config.PORT} is busy. Jarvis may already be running at {url}. If not, change PORT in .env.")
    print(f"\nJarvis is running at {url}\nUse Chrome or Edge for voice. Press Ctrl+C here to stop.\n")
    if open_browser:
        threading.Timer(1.5, webbrowser.open, [url]).start()
    uvicorn.run("jarvis.server:app", host="127.0.0.1", port=config.PORT, log_level="warning")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")  # old Windows consoles can't print every character
    parser = argparse.ArgumentParser(description="Jarvis voice assistant")
    parser.add_argument("--text", action="store_true", help="chat in the terminal")
    parser.add_argument("--check", action="store_true", help="test API keys and services")
    parser.add_argument("--no-browser", action="store_true", help="don't open the browser")
    options = parser.parse_args()
    if options.check:
        sys.exit(run_check())
    elif options.text:
        run_text()
    else:
        run_screen(not options.no_browser)
