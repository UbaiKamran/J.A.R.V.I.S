import speech_recognition as sr
import webbrowser
import pyttsx3
import pocketsphinx
import musicLibrary 
import requests
from client import aiProcess

recognizer = sr.Recognizer()
engine = pyttsx3.init()
newsapi = "Your News API heref"

def speak(text):
    engine.say(text)
    engine.runAndWait()

def processCommand(c):
    c_lower = c.lower()
    if "open google" in c_lower:
        webbrowser.open("https://google.com")
    elif "open facebook" in c_lower:
        webbrowser.open("https://facebook.com")
    elif "open github" in c_lower:
        webbrowser.open("https://github.com")
    elif "open youtube" in c_lower:
        webbrowser.open("https://youtube.com")
    elif c_lower.startswith("play"):
        song = c_lower.split(" ")[1]
        if song in musicLibrary.music:
            link = musicLibrary.music[song]
            webbrowser.open(link)
        else:
            speak("Sorry, song not found in your music library.")
    elif "news" in c_lower:
        r = requests.get(f"https://newsapi.org/v2/top-headlines?country=us&apiKey={"45ff8cde5b13471581164d0f6aaa714f"}")
        if r.status_code == 200:
            articles = r.json()["articles"][:3]
            for article in articles:
                speak(article["title"])
        else:
            speak("Sorry, I couldn't fetch the news.")
    else:
        #If command doesn't match any known pattern, it will use AI
        speak("Let me think...")
        reply = aiProcess(c)
        speak(reply)

if __name__ == "__main__":
    speak("Initializing Jarvis ...")
    while True:
        try:
            with sr.Microphone() as source:
                print("🎤 Listening for wake word...")
                audio = recognizer.listen(source, timeout=4, phrase_time_limit=2)
                wake = recognizer.recognize_google(audio)
                
                if wake.lower() == "jarvis":
                    speak("Yes?")
                    with sr.Microphone() as source:
                        print("🎤 Listening for command...")
                        audio = recognizer.listen(source)
                        command = recognizer.recognize_google(audio)
                        print(f"🗣️ Command: {command}")
                        processCommand(command)

        except Exception as e:
            print(f"⚠️ Error: {e}")
