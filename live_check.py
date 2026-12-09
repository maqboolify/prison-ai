# Sends real requests to the running app (with the real Groq AI).
# 1. Start the app in one terminal:   python app.py
# 2. Run this in a second terminal:   python live_check.py
import requests

URL = "http://127.0.0.1:5000/ask"


def send(title, body):
    response = requests.post(URL, json=body)
    print(f"\n{title}\n  Sent:   {body}\n  Status: {response.status_code}\n  Reply:  {response.json()}")
    return response.json()


send("1. Normal question", {"message": "What is the capital of France?"})
send("2. Number instead of text (non-string)", {"message": 98798797})
send("3. Empty message", {"message": ""})
send("4. Missing message field", {"level": "mild"})
send("5. Too long", {"message": "a" * 501})

# 6. Memory: tell it something, then ask about it
first = send("6a. Memory: tell it your name", {"message": "Hi, my name is Sam"})
history = [
    {"role": "user", "content": "Hi, my name is Sam"},
    {"role": "assistant", "content": first.get("answer", "")},
]
send("6b. Memory: ask for your name", {"message": "What is my name?", "history": history})

# 7. Angry voice: saves the audio so you can play it
response = requests.post("http://127.0.0.1:5000/speak",
                         json={"text": "Ugh, another question! Fine, Paris is the capital of France.", "level": "extreme"})
print(f"\n7. Angry voice\n  Status: {response.status_code}")
if response.status_code == 200:
    with open("angry_test.wav", "wb") as file:
        file.write(response.content)
    print("  Saved angry_test.wav - open it to listen")
else:
    print("  Reply:", response.json())
