# Jarvis

**Try it online: https://myjarviss.vercel.app** (use Chrome or Edge for voice)

A voice assistant for your computer and the web. Say "Jarvis", ask for something, and it answers aloud or does it: opens apps and sites, plays music, reads the news and weather, keeps notes and reminders, searches the web, and holds a conversation.

This is version 2. Version 1, written in my first semester, is kept unchanged in `legacy/`.

## Online or on your computer

| | [Online](https://myjarviss.vercel.app) | On your computer |
|---|---|---|
| Voice, weather, news, music, sums, notes, reminders | Yes | Yes |
| Open websites | Yes. If the browser blocks the new tab, press the link | Yes |
| Open apps, change the volume, show processor and memory | No | Yes, on Windows |
| AI answers | Once a key is added on the server | Once a key is added to `.env` |
| Notes and reminders are kept in | Your browser | `data/jarvis.json` |

## Start it on your computer

You need Windows, Python 3.10 or newer, and Chrome or Edge.

1. Open the file named `.env` (next to `main.py`) in Notepad or VS Code.
2. Paste at least one API key after its `=` sign and save.
3. Double-click `start.bat`. The first run installs everything and can take a few minutes.
4. Press the reactor and allow the microphone.

By hand, the same thing is:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

| Command | What it does |
|---|---|
| `python main.py` | Opens the Jarvis screen |
| `python main.py --check` | Tests every key and service. Run this before a demo |
| `python main.py --text` | Chat in the terminal, no microphone |

## Host your own copy

The online version runs on [Vercel](https://vercel.com), which finds `app.py` by itself. Import the repository there and press Deploy. To switch on AI answers, add `GEMINI_API_KEY` (and `GROQ_API_KEY` as a backup) under Settings → Environment Variables, then redeploy. Every visitor shares those keys and their free limits.

## API keys

One key is enough. Extra keys act as backups when a free limit runs out.

| Line in `.env` | Where to get it | Needed? | Free allowance (December 2026) |
|---|---|---|---|
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey | Yes, start here | Shown in AI Studio for your account |
| `GROQ_API_KEY` | https://console.groq.com/keys | Recommended backup | 100 requests a day; also Whisper speech-to-text |
| `OPENROUTER_API_KEY` | https://openrouter.ai/settings/keys | Optional | 50 requests a day |

Weather (Open-Meteo), news (BBC and Google News), web search, Wikipedia and the voice need no key.

Keep `.env` private. `.gitignore` already stops Git from uploading it. On the free tier, Google may use your messages to improve its products, so don't tell Jarvis secrets.

## Things to say

- "Jarvis, open YouTube" / "open calculator"
- "Jarvis, play Shape of You"
- "Jarvis, what's the weather in Karachi?"
- "Jarvis, read me the technology news"
- "Jarvis, remind me to call Ali in 10 minutes"
- "Jarvis, take a note that the assignment is due Monday"
- "Jarvis, what is 15 percent of 2400?"
- "Jarvis, should I carry an umbrella tomorrow, and remind me at 8 if so" (needs an AI key)

After a reply you have six seconds to ask a follow-up without saying "Jarvis". Press the reactor or Esc to interrupt.

## How it works

```
 Browser                          Python on this computer
 ───────                          ───────────────────────
 microphone → speech to text ──►  server.py     checks the request came from our page
 reactor screen                       │
                                  brain.py ──► commands.py   common request? run it at once
                                      │
                                      └─────► AI model       otherwise the AI answers,
                                      │                      choosing skills as it needs them
                                  skills.py      weather, news, music, apps, reminders ...
 speaker ◄── neural voice ◄────── reply
```

- **Two paths.** Common requests are matched by pattern and run instantly, without AI. Everything else goes to the AI, which can call the same skills.
- **Automatic backup.** If Gemini fails or reaches its limit, Groq takes over, then OpenRouter. The backup is told what has already been done, so an action is not repeated.
- **Your name.** `USER_NAME` in `.env` stays on the screen. The opening lines are in `OPENERS` in `jarvis/web/app.js`.
- **The reactor shows real data.** The outer ring is a 24-hour clock with reminders in gold, the arcs are processor, memory and battery (on your computer only), and the centre moves with the sound.
- **Online, visitors stay separate.** Notes, reminders and chat stay in each visitor's browser and travel with each request, so the server stores nothing. See `jarvis/visitor.py`.

## What was wrong with version 1

| Problem in version 1 | Version 2 |
|---|---|
| `ai.py` had a syntax error and could not start | Rewritten |
| `main.py` never called the AI, though it imported it | AI with skills and conversation memory |
| News was downloaded but never read out | Read aloud, on any topic |
| "play arabic song", or any song not in the list, crashed | Any song plays |
| Unrecognised speech raised an error because `command` did not exist yet | Proper states: waiting, listening, thinking, speaking |
| The API key was sent without `Bearer`, so it was always refused | Fixed and covered by a test |
| The AI model it used no longer exists on OpenRouter | Models are set in `.env` and have backups |
| Keys were typed into the code | Kept in `.env`, which Git ignores |
| Only the exact word "jarvis" worked, then a second recording | "Hey Jarvis, open YouTube" works in one breath |
| No time limits on network calls, so it could freeze | Every call has a time limit and a spoken error |
| Needed PyAudio, which is often hard to install | The browser handles the microphone |

## Safety

The version on your computer can control it, so:

- It listens on `127.0.0.1` only, and each request needs a secret token created at start-up. Another website cannot control it.
- The AI can open only the apps listed in `skills.py`. It cannot run commands or delete files.
- Arithmetic is evaluated by a small parser, never by Python's `eval`.

The online version has no computer to control: opening apps, volume and system readings are switched off.

## Limits

- Wake-word listening uses the browser's speech service, which sends audio to Google (Chrome) or Microsoft (Edge). Turn the microphone off when you don't need it.
- The Jarvis tab must stay open for reminders to be announced.
- The free voice (Edge TTS) is an unofficial service. If it stops, the browser's own voice is used.
- Opening apps and volume control work on Windows only.

## Add a skill

Write one function in `jarvis/skills.py`. The AI can use it straight away:

```python
@skill("Flip a coin.")
def flip_coin() -> str:
    return random.choice(["Heads.", "Tails."])
```

## Tests

```
pip install pytest
python -m pytest
```

## Credits

The Saira typeface is by Omnibus-Type, under the SIL Open Font License.
