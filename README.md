# PRISON.AI – Nagging Chatbot API

A Flask API that answers questions correctly through the Groq AI,
while complaining dramatically about its terrible hardware.

## Run it
1. `pip install -r requirements.txt`
2. Get a free key at https://console.groq.com/keys
3. Copy `.env.example` to `.env` and paste your key in it
4. `python app.py`
5. Open http://127.0.0.1:5000

## API
`POST /ask` with JSON:

    {
      "message": "What is my name?",
      "level": "dramatic",
      "history": [
        {"role": "user", "content": "My name is Maqbool"},
        {"role": "assistant", "content": "Ugh. Hello, Maqbool."}
      ]
    }

- `message` (required): text, 1 to 500 characters
- `level` (optional): mild, dramatic (default) or extreme
- `history` (optional): earlier messages, max 20 items; the last 10 are sent to the AI

Success (200): `{"answer": "...", "level": "dramatic", "tone": "nice"}`
`tone` is nice, rude or neutral, based on how the user wrote.
Bad input (400) or Groq failure (502): `{"error": "..."}`

## Tests
- `python test_app.py` checks every requirement (no API key needed)
- `python live_check.py` sends real requests to the running app (needs the app running and your key)

## Your own pictures
Put `logo.png` and `robot.png` in `static/images/`.
Until you add them, a placeholder robot is shown.
# prison-ai
