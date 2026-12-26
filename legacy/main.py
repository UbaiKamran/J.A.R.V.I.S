import speech_recognition as sr
import webbrowser
import pyttsx3
import pocketsphinx
import musicLibrary 
import requests
from client import aiProcess 

recognizer = sr.Recognizer()
engine =pyttsx3.init()
newsapi="Your News APi here"

def speak(text):
    engine.say(text)
    engine.runAndWait()

    
def processCommand(c):
    if "open google" in c.lower():
        webbrowser.open("https://google.com")
    elif "open facebook" in c.lower():
        webbrowser.open("https://facebook.com")
    elif "open github" in c.lower():
        webbrowser.open("https://github.com")
    elif "open youtube" in c.lower():
        webbrowser.open("https://youtube.com")
    elif c.lower().startswith("play"):
        song= c.lower().split(" ")[1]
        link=musicLibrary.music[song]
        webbrowser.open(link)

    elif "news"in c.lower():
        r = requests.get(f"https://newsapi.org/v2/top-headlines?country=us&apiKey={newsapi}")
if __name__=="__main__":
    speak("Initializing Jarvis ...")
    while True:
        # It will listen to the wake word "Jarvis"
        # It will obtain audio from Microphone
        r = sr.Recognizer()

        print("Recognizing...")


        try:
            with sr.Microphone() as source:
                print("Listening...")
                audio = r.listen(source , timeout=4 , phrase_time_limit=2)
            word = r.recognize_google(audio)
            if (word.lower()=="jarvis"):
                speak("Ya")
                #Listening for Command
                with sr.Microphone() as source:
                    print("Jarvis Active...")
                    audio = r.listen(source)
                    command = r.recognize_google(audio)
            print(command)

            processCommand(command)
        except Exception as e :
            print("Error; {0}".format(e)) 


