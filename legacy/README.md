# 🤖 Jarvis - AI Voice Assistant

![Python Version](https://img.shields.io/badge/python-3.8%2B-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Status](https://img.shields.io/badge/status-active-success.svg)

Jarvis is a powerful, voice-activated personal assistant built in Python. It leverages advanced speech recognition, natural language processing, and text-to-speech technologies to automate daily tasks, provide information, and engage in intelligent conversations.

## ✨ Features

*   **🗣️ Voice Activation:** Wake word detection listening for "Jarvis".
*   **🌐 Web Navigation:** Instantly open popular websites like Google, YouTube, Facebook, and GitHub using voice commands.
*   **🎵 Music Playback:** Play specific songs from a pre-configured music library on YouTube.
*   **📰 Daily News:** Fetches and reads aloud the top US headlines using the NewsAPI.
*   **🧠 Intelligent Conversations:** Integrates with OpenRouter AI (Mistral-7B) to answer complex queries and hold intelligent conversations when a command is not explicitly recognized.

## 📁 Project Structure

*   `main.py` - The core script containing the voice recognition loop and command execution logic.
*   `client.py` - Handles communication with the OpenRouter AI API for natural language processing.
*   `musicLibrary.py` - A dictionary mapping song names to their respective YouTube URLs.
*   `requirements.txt` - Lists all Python dependencies required to run the project.

## 🚀 Getting Started

### Prerequisites

Ensure you have Python 3.8 or higher installed on your system. You will also need active API keys for:
*   [NewsAPI](https://newsapi.org/)
*   [OpenRouter](https://openrouter.ai/)

### Installation

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/yourusername/jarvis-ai-assistant.git
    cd jarvis-ai-assistant
    ```

2.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```
    *(Note: If you encounter issues with `SpeechRecognition` or `pocketsphinx`, you may need to install `PyAudio` separately depending on your operating system.)*

3.  **Configure API Keys:**
    *   Open `main.py` and replace the placeholder `newsapi` variable with your actual NewsAPI key.
    *   Open `client.py` and replace the OpenRouter Bearer token with your actual API key.

### Usage

1.  Run the main script:
    ```bash
    python main.py
    ```
2.  Wait for the "Initializing Jarvis..." audio prompt.
3.  Say **"Jarvis"** to wake the assistant.
4.  Once activated, give a command like:
    *   *"Open YouTube"*
    *   *"Play skyfall"*
    *   *"Tell me the news"*
    *   *"What is ethical hacking?"*

## 🛠️ Built With

*   [SpeechRecognition](https://pypi.org/project/SpeechRecognition/) - For understanding spoken commands.
*   [pyttsx3](https://pypi.org/project/pyttsx3/) - For offline text-to-speech conversion.
*   [Requests](https://pypi.org/project/requests/) - For making HTTP requests to APIs.
*   [Mistral AI](https://mistral.ai/) via OpenRouter - For generating intelligent responses.

## ⚠️ Known Limitations
* The assistant currently relies on hardcoded API keys, which should ideally be migrated to environment variables for better security.
* Error handling for missing microphone permissions or network drops is still minimal and could be improved.

## 🤝 Contributing
Contributions, issues, and feature requests are welcome! Feel free to check the issues page.

## 📝 License
This project is licensed under the MIT License.
