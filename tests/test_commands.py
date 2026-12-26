from datetime import datetime

import pytest

from jarvis.commands import match

NOON = datetime(2026, 1, 10, 12, 0)


@pytest.mark.parametrize("said, expected", [
    ("Open YouTube", ("open_website", {"site": "youtube"})),
    ("Jarvis, open google please", ("open_website", {"site": "google"})),
    ("open notepad", ("open_app", {"app": "notepad"})),
    ("open example.com", ("open_website", {"site": "example.com"})),
    ("play skyfall", ("play_music", {"song": "skyfall"})),
    ("Play arabic song", ("play_music", {"song": "arabic song"})),          # crashed in version 1
    ("play", ("play_music", {"song": ""})),                                 # crashed in version 1
    ("play shape of you on youtube", ("play_music", {"song": "shape of you"})),
    ("what time is it?", ("get_time", {})),
    ("What's the weather?", ("get_weather", {})),
    ("weather in New York", ("get_weather", {"city": "new york"})),
    ("what's the weather like in Karachi today", ("get_weather", {"city": "karachi"})),
    ("tell me the news", ("get_news", {"topic": ""})),
    ("Read me the technology news", ("get_news", {"topic": "technology"})),
    ("latest news about cricket", ("get_news", {"topic": "cricket"})),
    ("take a note that Ali owes me 500", ("add_note", {"text": "Ali owes me 500"})),
    ("delete note two", ("delete_note", {"number": 2})),
    ("volume up", ("control_media", {"action": "up"})),
    ("what is 12 times 7", ("calculate", {"expression": "12 * 7"})),
    ("what is 15 percent of 200", ("calculate", {"expression": "15/100*200"})),
    ("calculate 1,200 / 4", ("calculate", {"expression": "1200 / 4"})),
    ("remind me to call Mum in 10 minutes", ("set_reminder", {"text": "call Mum", "minutes_from_now": 10})),
    ("remind me in half an hour to stretch", ("set_reminder", {"text": "stretch", "minutes_from_now": 30})),
    ("remind me to pray at 5", ("set_reminder", {"text": "pray", "at_time": "17:00"})),
    ("remind me to wake up at 6:30 a.m.", ("set_reminder", {"text": "wake up", "at_time": "06:30"})),
])
def test_instant_commands(said, expected):
    assert match(said, NOON) == expected


@pytest.mark.parametrize("said", [
    "what does newsworthy mean", "play chess with me", "open youtube and play skyfall", "what is ethical hacking?",
    "is good news coming tomorrow", "remind me to call Ali tomorrow", "who is Alan Turing", "what is 5", "Jarvis",
])
def test_everything_else_goes_to_the_ai(said):
    assert match(said, NOON) is None
