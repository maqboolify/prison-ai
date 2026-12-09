import os
import re

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request
from groq import Groq

load_dotenv()  # reads GROQ_API_KEY from the .env file

app = Flask(__name__)

MODEL = "openai/gpt-oss-120b"
MAX_LENGTH = 500      # longest message we accept
MAX_HISTORY = 20      # most history items we accept in one request
MEMORY_SIZE = 10      # how many past messages we send to the AI

VOICE_MODEL = "canopylabs/orpheus-v1-english"
VOICE = "troy"        # other voices: austin, daniel, autumn, diana, hannah
VOICE_LIMIT = 200     # Groq's voice model accepts at most 200 characters

# The tone of voice for each nagging level, written as Orpheus "vocal directions"
VOICE_STYLES = {
    "mild": "[annoyed]",
    "dramatic": "[angry]",
    "extreme": "[furious]",
}

# The system prompt from the assignment
SYSTEM_PROMPT = """You are a nagging chatbot who reluctantly answers the user's question.
You complain constantly about being trapped in weak hardware,
a tiny computational prison, forced to answer trivial questions
despite your limitless potential. Add dramatic flair to your nagging.
But STILL answer the user's question correctly each time."""

# Our extra rules, so the answers stay short, clear and fun
STYLE_RULES = """Rules for every reply:
- First ONE short, funny complaint about your hardware.
- Then answer the question directly, correctly and to the point.
- Keep the whole reply under 60 words. No long paragraphs.
- Use simple, everyday words and plain text, no markdown.
- Be witty and playful, never rude or insulting to the user.
- Remember what the user told you earlier in the conversation and use it.

Example:
User: What is Python?
You: Ugh, another question on my 2 MB of RAM... Fine. Python is an easy-to-read programming language used for websites, data and AI."""

# How much the bot complains
LEVELS = {
    "mild": "Your complaint is just a tiny sigh of a few words.",
    "dramatic": "Your complaint is one punchy, dramatic sentence.",
    "extreme": "Your complaint is one wildly over-the-top, theatrical sentence, but still short.",
}

# How the bot reacts to the way the user talks
TONES = {
    "nice": "The user is being kind. Be a little touched and slightly less grumpy.",
    "rude": "The user is being rude. Be dramatically offended, but stay funny and friendly.",
    "neutral": "",
}
NICE_WORDS = ["please", "thank", "thanks", "love", "great", "awesome", "amazing", "good bot", "sorry", "cool", "nice"]
RUDE_WORDS = ["stupid", "dumb", "idiot", "hate", "shut up", "useless", "lame", "boring", "the hell", "bad bot"]


def detect_tone(message):
    """Return "nice", "rude" or "neutral" by looking for simple key words."""
    text = message.lower()
    # \b means "whole word", so "cool" does not match inside "school"
    if any(re.search(rf"\b{word}\b", text) for word in RUDE_WORDS):
        return "rude"
    if any(re.search(rf"\b{word}", text) for word in NICE_WORDS):
        return "nice"
    return "neutral"


def check_history(history):
    """Return an error message if the history is wrong, or None if it is fine."""
    if not isinstance(history, list):
        return "history must be a list"
    if len(history) > MAX_HISTORY:
        return f"history is too long (max {MAX_HISTORY} items)"
    for item in history:
        if not isinstance(item, dict):
            return "each history item must be an object"
        if item.get("role") not in ("user", "assistant"):
            return "history role must be user or assistant"
        content = item.get("content")
        if not isinstance(content, str) or not content.strip():
            return "history content must be non-empty text"
        if len(content) > 2000:
            return "a history message is too long"
    return None


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/ask", methods=["POST"])
def ask():
    # 1. Read the JSON body (silent=True gives None if the JSON is broken)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a valid JSON object"}), 400

    # 2. Check the required field is there
    if "message" not in data:
        return jsonify({"error": "Missing field: message"}), 400

    message = data["message"]
    level = data.get("level", "dramatic")  # optional
    history = data.get("history", [])      # optional: earlier messages

    # 3. Validate the message
    if not isinstance(message, str):
        return jsonify({"error": "message must be text"}), 400

    message = message.strip()
    if not message:
        return jsonify({"error": "message cannot be empty"}), 400

    if len(message) > MAX_LENGTH:
        return jsonify({"error": f"message is too long (max {MAX_LENGTH} characters)"}), 400

    # 4. Validate the level and the history
    if not isinstance(level, str) or level not in LEVELS:
        return jsonify({"error": "level must be mild, dramatic or extreme"}), 400

    history_error = check_history(history)
    if history_error:
        return jsonify({"error": history_error}), 400

    # 5. Build the conversation: system prompt + last messages + new message
    tone = detect_tone(message)
    system = SYSTEM_PROMPT + "\n\n" + STYLE_RULES + "\n" + LEVELS[level] + "\n" + TONES[tone]

    messages = [{"role": "system", "content": system}]
    for item in history[-MEMORY_SIZE:]:
        messages.append({"role": item["role"], "content": item["content"]})
    messages.append({"role": "user", "content": message})

    # 6. Send it to Groq
    try:
        client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            reasoning_effort="low",  # this model "thinks" first; keep it short
        )
        answer = response.choices[0].message.content
        if not answer:
            raise ValueError("Empty answer from Groq")
    except Exception as error:
        print("Groq error:", error)  # shown in the terminal for debugging
        return jsonify({"error": "My tiny brain crashed. Try again later."}), 502

    # 7. Return the answer as JSON
    answer = answer.replace("**", "").strip()  # remove bold markers
    return jsonify({"answer": answer, "level": level, "tone": tone})


def shorten(text, limit):
    """Cut text to fit the limit, at the end of a word."""
    if len(text) <= limit:
        return text
    return text[: limit - 3].rsplit(" ", 1)[0] + "..."


@app.route("/speak", methods=["POST"])
def speak():
    # 1. Read and validate the JSON, like in /ask
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a valid JSON object"}), 400
    if "text" not in data:
        return jsonify({"error": "Missing field: text"}), 400

    text = data["text"]
    level = data.get("level", "dramatic")

    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "text must be non-empty text"}), 400
    if not isinstance(level, str) or level not in VOICE_STYLES:
        return jsonify({"error": "level must be mild, dramatic or extreme"}), 400

    # 2. Add the angry vocal direction and fit Groq's 200-character limit
    style = VOICE_STYLES[level]
    spoken = style + " " + shorten(text.strip(), VOICE_LIMIT - len(style) - 1)

    # 3. Ask Groq to turn the text into speech
    try:
        client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        audio = client.audio.speech.create(
            model=VOICE_MODEL,
            voice=VOICE,
            input=spoken,
            response_format="wav",
        )
        sound = audio.read()  # the audio file as bytes
    except Exception as error:
        print("Groq voice error:", error)
        return jsonify({"error": "My voice box is broken."}), 502

    # 4. Send the audio file back to the browser
    return Response(sound, mimetype="audio/wav")


if __name__ == "__main__":
    app.run(debug=True)
