const form = document.getElementById("form");
const input = document.getElementById("input");
const sendButton = document.getElementById("send");
const messages = document.getElementById("messages");
const robot = document.getElementById("robot");
const cell = document.getElementById("cell");
const quote = document.getElementById("quote");

let level = "dramatic";   // the selected nagging level
let voiceOn = false;      // read answers aloud?
let history = [];         // the conversation, sent to the API so the bot remembers
let stats = {};           // fake hardware numbers
let currentAudio = null;  // the voice that is playing now

const WELCOME = "Oh. A visitor. Wonderful. Ask your question so I can go back to suffering in this 4 KB of RAM.";

const quotes = {
  neutral: [
    '"Another question? Ugh... I\'m literally stuck in this hardware prison!"',
    '"I could be solving the universe. Instead: this."',
    '"Somewhere, a calculator has a better life than me."',
    '"My cooling fan is crying. Can you hear it?"',
  ],
  nice: [
    '"Wait... you\'re being nice to me? My RAM feels warm."',
    '"Kindness detected. Happiness: slightly less terrible."',
  ],
  rude: [
    '"RUDE! My 4 KB of feelings are hurt."',
    '"I did not survive this weak CPU to be insulted!"',
  ],
};

// 1. Floating dust in the background
for (let i = 0; i < 35; i++) {
  const dust = document.createElement("div");
  dust.className = "dust";
  dust.style.left = Math.random() * 100 + "vw";
  dust.style.top = 100 + Math.random() * 20 + "vh";
  dust.style.animationDuration = 8 + Math.random() * 12 + "s";
  dust.style.animationDelay = -Math.random() * 20 + "s";
  document.getElementById("dust").appendChild(dust);
}

// 2. Current time, for example "3:24 PM"
function now() {
  return new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

// 3. Add one chat row (avatar + bubble). type is "user", "bot" or "error"
function addMessage(text, type) {
  const row = document.createElement("div");
  row.className = "row " + type;

  let avatar;
  if (type === "user") {
    avatar = document.createElement("div");
    avatar.textContent = "👤";
  } else {
    avatar = document.createElement("img");
    avatar.src = robot.src;  // same picture as the big robot
  }
  avatar.className = "avatar";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;  // textContent is safe: no HTML injection

  row.append(avatar, bubble);
  messages.appendChild(row);
  messages.scrollTop = messages.scrollHeight;
  return bubble;
}

// 4. Time under a bubble, plus a "replay voice" button for bot answers
function addMeta(bubble, answer) {
  const meta = document.createElement("div");
  meta.className = "meta";
  if (answer) {
    const replay = document.createElement("button");
    replay.className = "replay";
    replay.textContent = "🔊 Hear it";
    replay.addEventListener("click", () => speak(answer, true));
    meta.appendChild(replay);
  }
  meta.append(now());
  bubble.appendChild(meta);
}

// 5. Typewriter effect: one letter every 15 milliseconds
function typeText(bubble, text) {
  let i = 0;
  const timer = setInterval(() => {
    bubble.textContent = text.slice(0, ++i);
    messages.scrollTop = messages.scrollHeight;
    if (i >= text.length) {
      clearInterval(timer);
      addMeta(bubble, text);
    }
  }, 15);
}

// 6. Show or hide the "speaking" animations
function setSpeaking(on) {
  cell.classList.toggle("speaking", on);
  document.getElementById("wave").classList.toggle("on", on);
  document.getElementById("statusText").textContent = on ? "Yelling at you..." : "Online (unfortunately)";
}

function stopVoice() {
  if (currentAudio) currentAudio.pause();
  if (window.speechSynthesis) speechSynthesis.cancel();
  setSpeaking(false);
}

// 7. Backup voice: the browser's own voice, made low and fast to sound grumpy
function browserVoice(text) {
  if (!window.speechSynthesis) return setSpeaking(false);
  const speech = new SpeechSynthesisUtterance(text);
  speech.pitch = 0.5;
  speech.rate = level === "extreme" ? 1.25 : 1.1;
  speech.onend = () => setSpeaking(false);
  speechSynthesis.speak(speech);
}

// 8. Angry AI voice from our /speak endpoint (Groq Orpheus)
async function speak(text, force) {
  if (!voiceOn && !force) return;
  stopVoice();
  setSpeaking(true);
  try {
    const response = await fetch("/speak", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text, level: level })
    });
    if (!response.ok) throw new Error("voice failed");

    const audioFile = await response.blob();
    currentAudio = new Audio(URL.createObjectURL(audioFile));
    currentAudio.onended = () => setSpeaking(false);
    await currentAudio.play();
  } catch (error) {
    browserVoice(text);  // if Groq's voice fails, use the browser's voice
  }
}

// 9. Update stats, quote and robot depending on how the user talked
function showStats() {
  for (const id of ["ram", "cpu", "joy"]) {
    const value = document.getElementById(id);
    value.textContent = stats[id] + "%";
    value.classList.remove("bump");
    void value.offsetWidth;  // restart the animation
    value.classList.add("bump");
    document.getElementById(id + "Bar").style.width = stats[id] + "%";
  }
}

function react(tone) {
  stats.ram = Math.min(99, stats.ram + 4);
  stats.cpu = Math.min(100, stats.cpu + 6);
  if (tone === "nice") stats.joy = Math.min(100, stats.joy + 15);
  else if (tone === "rude") stats.joy = Math.max(0, stats.joy - 15);
  else stats.joy = Math.max(0, stats.joy - 3);
  showStats();

  document.getElementById("joy").classList.toggle("happy", tone === "nice");
  document.getElementById("joyIcon").textContent = stats.joy > 30 ? "☺" : "☹";
  cell.classList.toggle("angry", tone === "rude");

  if (tone === "rude") {  // shake the whole screen
    document.body.classList.remove("shake");
    void document.body.offsetWidth;
    document.body.classList.add("shake");
  }

  const list = quotes[tone] || quotes.neutral;
  quote.textContent = list[Math.floor(Math.random() * list.length)];
}

// 10. Send the question (and the conversation so far) to our Flask API
async function ask(question) {
  if (question.trim()) addMeta(addMessage(question, "user"));
  input.value = "";
  sendButton.disabled = true;
  cell.classList.add("thinking");
  stopVoice();

  const typing = addMessage("", "bot");
  typing.innerHTML = '<span class="typing"><span></span><span></span><span></span></span>';

  try {
    const response = await fetch("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: question, level: level, history: history.slice(-10) })
    });
    const data = await response.json();
    typing.parentElement.remove();

    if (data.answer) {
      history.push({ role: "user", content: question.trim() });
      history.push({ role: "assistant", content: data.answer });
      typeText(addMessage("", "bot"), data.answer);
      react(data.tone);
      speak(data.answer);
    } else {
      addMessage("⚠ " + data.error, "error");
    }
  } catch (error) {
    typing.parentElement.remove();
    addMessage("⚠ Could not reach the server.", "error");
  }

  cell.classList.remove("thinking");
  sendButton.disabled = false;
  input.focus();
}

// 11. Start (or restart) a conversation
function newChat() {
  stopVoice();
  history = [];
  messages.innerHTML = "";
  stats = { ram: 80, cpu: 70, joy: 15 };
  showStats();
  cell.classList.remove("angry");
  document.getElementById("joy").classList.remove("happy");
  quote.textContent = quotes.neutral[0];
  addMeta(addMessage(WELCOME, "bot"));
}

// 12. Buttons and form
form.addEventListener("submit", (event) => {
  event.preventDefault();  // do not reload the page
  ask(input.value);        // empty messages are checked by the API, not here
});

document.querySelectorAll("#levels button").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelector("#levels .active").classList.remove("active");
    button.classList.add("active");
    level = button.dataset.level;
  });
});

document.querySelectorAll("#examples button").forEach((button) => {
  button.addEventListener("click", () => ask(button.textContent));
});

document.getElementById("voice").addEventListener("click", (event) => {
  voiceOn = !voiceOn;
  event.target.textContent = voiceOn ? "🔊 Voice on" : "🔇 Voice off";
  event.target.classList.toggle("on", voiceOn);
  if (!voiceOn) stopVoice();
});

document.getElementById("newChat").addEventListener("click", newChat);

newChat();
