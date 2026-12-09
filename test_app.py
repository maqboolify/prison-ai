# Checks every requirement of the project.
# Run with: python test_app.py
# No API key needed: Groq is replaced by a fake one ("mock") for these tests.
from unittest.mock import patch

import app

client = app.app.test_client()
passed = 0


def check(title, condition):
    """Print PASS, or stop with FAIL."""
    global passed
    assert condition, "FAIL: " + title
    passed += 1
    print("PASS:", title)


def ask(**request_data):
    return client.post("/ask", **request_data)


def fake_groq(answer="Ugh, my tiny CPU... Fine. Python is a programming language."):
    """Replace Groq with a fake that always returns the same answer."""
    fake = patch.object(app, "Groq").start()
    fake.return_value.chat.completions.create.return_value.choices[0].message.content = answer
    return fake.return_value.chat.completions.create


print("\n--- Requirement: /ask POST endpoint returns JSON ---")
create = fake_groq()
response = ask(json={"message": "What is Python?"})
check("/ask answers with status 200", response.status_code == 200)
check("reply is JSON with an answer", "answer" in response.get_json())
check("GET /ask is not allowed (POST only)", client.get("/ask").status_code == 405)

print("\n--- Requirement: user input + system prompt are sent to Groq ---")
sent = create.call_args.kwargs["messages"]
check("first message is the system prompt", sent[0]["role"] == "system")
check("system prompt is the assignment's prompt", app.SYSTEM_PROMPT in sent[0]["content"])
check("last message is the user's question", sent[-1] == {"role": "user", "content": "What is Python?"})

print("\n--- Edge case: empty user message ---")
check("empty text gives 400", ask(json={"message": ""}).status_code == 400)
check("only spaces gives 400", ask(json={"message": "    "}).status_code == 400)

print("\n--- Edge case: non-string user message ---")
check("number gives 400", ask(json={"message": 98798797}).status_code == 400)
check("list gives 400", ask(json={"message": ["hi"]}).status_code == 400)
check("true/false gives 400", ask(json={"message": True}).status_code == 400)
check("null gives 400", ask(json={"message": None}).status_code == 400)
check("number written as text is fine", ask(json={"message": "98798797"}).status_code == 200)

print("\n--- Edge case: missing fields ---")
check("no message field gives 400", ask(json={}).status_code == 400)
check("wrong field name gives 400", ask(json={"msg": "hi"}).status_code == 400)

print("\n--- Validation: overly long text ---")
check("501 characters gives 400", ask(json={"message": "a" * 501}).status_code == 400)
check("500 characters is fine", ask(json={"message": "a" * 500}).status_code == 200)

print("\n--- Validation: broken requests ---")
check("invalid JSON gives 400", ask(data="{message: oops", content_type="application/json").status_code == 400)
check("plain text body gives 400", ask(data="hello").status_code == 400)
check("JSON list body gives 400", ask(json=["hi"]).status_code == 400)
check("unknown level gives 400", ask(json={"message": "hi", "level": "angry"}).status_code == 400)

print("\n--- Extra: memory (history) ---")
history = [
    {"role": "user", "content": "My name is Sam"},
    {"role": "assistant", "content": "Ugh. Hello, Sam."},
]
check("valid history is accepted", ask(json={"message": "What is my name?", "history": history}).status_code == 200)
sent = create.call_args.kwargs["messages"]
check("history is sent to Groq", sent[1]["content"] == "My name is Sam")
long_history = [{"role": "user", "content": f"message {i}"} for i in range(20)]
ask(json={"message": "hi", "history": long_history})
check("only the last 10 history messages are sent", len(create.call_args.kwargs["messages"]) == 12)
check("history that is not a list gives 400", ask(json={"message": "hi", "history": "Sam"}).status_code == 400)
check("unknown role gives 400", ask(json={"message": "hi", "history": [{"role": "admin", "content": "x"}]}).status_code == 400)
check("history with a number gives 400", ask(json={"message": "hi", "history": [{"role": "user", "content": 5}]}).status_code == 400)
check("too many history items gives 400", ask(json={"message": "hi", "history": long_history * 2}).status_code == 400)

print("\n--- Extra: reacts to how the user talks ---")
check("polite message is 'nice'", ask(json={"message": "Thanks a lot!"}).get_json()["tone"] == "nice")
check("rude message is 'rude'", ask(json={"message": "you are stupid"}).get_json()["tone"] == "rude")
check("normal message is 'neutral'", ask(json={"message": "What is 2+2?"}).get_json()["tone"] == "neutral")
check("'school' is not mistaken for 'cool'", app.detect_tone("my school") == "neutral")

print("\n--- Error handling: Groq fails ---")
patch.stopall()
with patch.object(app, "Groq", side_effect=Exception("no connection")):
    response = ask(json={"message": "hi"})
check("Groq failure gives 502, not a crash", response.status_code == 502)
check("error reply is JSON", "error" in response.get_json())

print("\n--- Extra: angry voice (/speak) ---")
def speak(**request_data):
    return client.post("/speak", **request_data)

check("missing text gives 400", speak(json={}).status_code == 400)
check("empty text gives 400", speak(json={"text": "  "}).status_code == 400)
check("number instead of text gives 400", speak(json={"text": 42}).status_code == 400)
check("invalid JSON gives 400", speak(data="{oops", content_type="application/json").status_code == 400)
check("unknown level gives 400", speak(json={"text": "hi", "level": "calm"}).status_code == 400)

fake = patch.object(app, "Groq").start()
fake.return_value.audio.speech.create.return_value.read.return_value = b"RIFF fake audio"
response = speak(json={"text": "Ugh. Fine. " * 40, "level": "dramatic"})
sent_text = fake.return_value.audio.speech.create.call_args.kwargs["input"]
check("voice returns an audio file", response.status_code == 200 and response.mimetype == "audio/wav")
check("text is shortened to Groq's 200-character limit", len(sent_text) <= 200)
check("angry vocal direction is added", sent_text.startswith("[angry]"))
patch.stopall()

with patch.object(app, "Groq", side_effect=Exception("no connection")):
    check("voice failure gives 502, not a crash", speak(json={"text": "hi"}).status_code == 502)

print(f"\nAll {passed} tests passed")
