import requests

def aiProcess(prompt):
    headers = {
        "Authorization": "Your API here",        "Content-Type": "application/json"
    }

    data = {
        "model": "mistralai/mistral-7b-instruct",  
        "messages": [
            {"role": "system", "content": "You are Jarvis, a helpful AI assistant."},
            {"role": "user", "content": prompt}
        ]
    }

    response = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)

    if response.status_code == 200:
        return response.json()["choices"][0]["message"]["content"]
    else:
        print(f"❌ Error {response.status_code}: {response.text}")
        return "Jarvis couldn't respond."

#Example:
# print(aiProcess("What is ethical hacking?"))
