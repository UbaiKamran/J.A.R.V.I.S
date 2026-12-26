"use strict";
// States: off -> standby (waiting for "Jarvis") -> listening -> thinking -> speaking -> listening ...

const $ = id => document.getElementById(id);
const TOKEN = document.querySelector('meta[name="jarvis-token"]').content;
const WAKE = /\b(?:hey |ok |okay )?(?:jarvis|jarvish|jarves|jervis|javis|jarvas)\b[\s,.!?]*/i;
const STOP = /^(?:stop|cancel|never ?mind|that's all|go to sleep|thank you|thanks)[.!]?$/i;
const COMMAND_WAIT = 8000, FOLLOW_UP_WAIT = 6000;

let state = "off";
let setup = { user: "Sir", language: "en-US", brains: [], whisper: false, cloud: false };
let micOn = false;        // the user wants hands-free listening
let spoken = true;        // read replies aloud
let audioCtx = null, micStream = null, micAnalyser = null;
let playing = null;       // { stop() } for the reply being spoken
let sleepTimer = 0;
let weatherNow = null, weatherLoaded = Promise.resolve();
let upcoming = 0;         // reminders still to come
const reminderQueue = [];

// Online, notes and reminders live in this browser and the chat in this tab. The server keeps nothing.
let chat = [];
let saved = { notes: [], reminders: [] };
try { saved = { ...saved, ...JSON.parse(localStorage.getItem("jarvis")) }; } catch { /* storage is blocked or damaged */ }
function save(notes, reminders) {
  saved = { notes, reminders };
  try { localStorage.setItem("jarvis", JSON.stringify(saved)); } catch { /* storage is blocked */ }
}

// ---------- server ----------

async function api(path, options = {}) {
  let r;
  try {
    r = await fetch(path, { ...options, headers: { "X-Jarvis-Token": TOKEN, ...options.headers } });
  } catch {
    throw new Error(setup.cloud ? "I can't reach the server. Check your internet connection." : "Jarvis isn't running. Start it again with: python main.py");
  }
  if (!r.ok) {
    const detail = (await r.json().catch(() => ({}))).detail;
    throw new Error(typeof detail === "string" ? detail : `Jarvis returned error ${r.status}.`);
  }
  return r;
}
const post = (path, data) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });

// ---------- screen ----------

function restingText() {
  if (!micOn || Ears.kind !== "browser") return state === "off" ? "Press the reactor to switch me on" : "Press the reactor to talk";
  return "Say “Jarvis” to wake me";
}

function setState(next, text) {
  state = next;
  document.body.dataset.state = next;
  Reactor.setState(next);
  const line = text || { off: restingText(), standby: restingText(), listening: "I'm listening", thinking: "Working on it", speaking: "Press the reactor to stop me" }[next];
  if ($("status").textContent !== line) {
    $("status").textContent = line;
    $("status").getAnimations().forEach(a => { a.cancel(); a.play(); });
  }
  $("reactor-label").textContent = { off: "Switch Jarvis on", standby: "Talk to Jarvis", listening: "Stop listening", thinking: "Jarvis is working", speaking: "Stop speaking" }[next];
  $("mic-off").hidden = !micOn;
  document.querySelector("form button").disabled = next === "thinking";
  if (next !== "speaking") Reactor.listenTo(next === "listening" ? micAnalyser : null);
}

function addEntry(kind, text, note, links = []) {
  $("empty")?.remove();
  const box = document.createElement(kind === "you" ? "p" : "div");
  box.className = kind;
  if (kind === "you") box.textContent = text;
  else {
    const p = document.createElement("p");
    // Words appear one after another, at most three seconds in all.
    const words = text.split(/(?<=\s)/), gap = Math.min(55, 3000 / words.length);
    words.forEach((word, i) => {
      const span = document.createElement("span");
      span.textContent = word;
      span.style.animationDelay = `${i * gap}ms`;
      p.append(span);
    });
    box.append(p);
    if (note) {
      const small = document.createElement("small");
      small.textContent = note;
      box.append(small);
    }
    for (const url of links) {
      const a = document.createElement("a");
      a.href = url; a.target = "_blank"; a.rel = "noopener";
      a.textContent = `Open ${new URL(url).hostname.replace(/^www\./, "")}`;
      box.append(a);
    }
  }
  $("log").append(box);
  $("log").scrollTop = $("log").scrollHeight;
}

// ---------- conversation ----------

async function ask(text) {
  text = text.trim();
  if (!text || state === "thinking") return;
  stopSpeaking();
  pauseEars();
  $("caption").textContent = "";
  addEntry("you", text);
  setState("thinking");
  try {
    const question = { text };
    if (setup.cloud) question.visitor = { ...saved, history: chat, offset: -new Date().getTimezoneOffset() };
    const answer = await (await post("/api/chat", question)).json();
    if (setup.cloud) {
      chat = answer.visitor.history;
      save(answer.visitor.notes, answer.visitor.reminders);
      answer.open.forEach(url => window.open(url, "_blank", "noopener"));  // may be blocked, so a link is shown too
    }
    const used = [...new Set(answer.actions.map(a => a.skill.replaceAll("_", " ") + (a.ok ? "" : " (failed)")))];
    const note = answer.source === "Instant command" ? "Instant, no AI needed"
      : ["Error", "Setup"].includes(answer.source) ? "" : `${answer.source}${used.length ? `, using ${used.join(", ")}` : ""}`;
    addEntry(answer.source === "Error" ? "jarvis problem" : "jarvis", answer.reply, note, answer.open);
    await speak(answer.reply);
    afterReply(true);
  } catch (e) {
    addEntry("jarvis problem", e.message);
    afterReply(false);
  }
}

function afterReply(followUp) {
  if (state === "listening") return;   // the user already interrupted
  if (reminderQueue.length) return announceReminder();
  if (micOn && followUp && Ears.kind === "browser") listenNow(FOLLOW_UP_WAIT);
  else rest();
}

function rest() {
  clearTimeout(sleepTimer);
  $("caption").textContent = "";
  setState("standby");
  if (micOn) Ears.start();
}

async function announceReminder() {
  const reminder = reminderQueue.shift();
  const line = `Sir, here is your reminder: ${reminder.text}.`;
  pauseEars();
  addEntry("jarvis reminder", line);
  await speak(line);
  afterReply(false);
}

// ---------- mouth ----------

async function speak(text) {
  if (!spoken || !audioCtx) return;
  let stopped = false, finish;
  const done = new Promise(resolve => { finish = resolve; });
  const job = { stop() { stopped = true; finish(); } };
  playing = job;
  setState("speaking");
  play(text, job, finish, () => stopped);  // not awaited, so stop() works even while the voice loads
  await done;
  if (playing === job) playing = null;
}

async function play(text, job, finish, isStopped) {
  try {
    const data = await (await post("/api/speak", { text: text.slice(0, 4000) })).arrayBuffer();
    if (!isStopped()) {
      const source = audioCtx.createBufferSource(), analyser = audioCtx.createAnalyser();
      analyser.fftSize = 512;
      source.buffer = await audioCtx.decodeAudioData(data);
      source.connect(analyser).connect(audioCtx.destination);
      if (!isStopped()) {
        source.onended = finish;
        job.stop = () => { source.stop(); finish(); };
        Reactor.listenTo(analyser);
        source.start();
      }
    }
  } catch {
    // The neural voice is unavailable, so use the browser's own.
    if (!isStopped() && "speechSynthesis" in window) {
      const words = new SpeechSynthesisUtterance(text);
      words.lang = "en-GB";
      words.onend = words.onerror = finish;
      job.stop = () => { speechSynthesis.cancel(); finish(); };
      speechSynthesis.speak(words);
    } else finish();
  }
}

function stopSpeaking() {
  const job = playing;
  playing = null;
  job?.stop();
}

function chime() {
  if (!audioCtx) return;
  const tone = audioCtx.createOscillator(), volume = audioCtx.createGain(), t = audioCtx.currentTime;
  tone.frequency.setValueAtTime(660, t);
  tone.frequency.setValueAtTime(990, t + .08);
  volume.gain.setValueAtTime(.07, t);
  volume.gain.exponentialRampToValueAtTime(.001, t + .22);
  tone.connect(volume).connect(audioCtx.destination);
  tone.start(t);
  tone.stop(t + .23);
}

// ---------- ears ----------

// Chrome and Edge recognise speech themselves, which allows the wake word.
const BrowserEars = Recognition => {
  let wanted = false, networkErrors = 0;
  const rec = new Recognition();
  rec.continuous = true;
  rec.interimResults = true;
  const begin = () => { try { rec.start(); } catch { /* already running */ } };
  rec.onend = () => { if (wanted) setTimeout(() => wanted && begin(), 250); };
  rec.onerror = e => {
    if (e.error === "not-allowed" || e.error === "service-not-allowed") {
      turnMicOff("The microphone is blocked. Allow it from the icon beside the address bar.");
    } else if (e.error === "audio-capture") {
      turnMicOff("No microphone found. Plug one in, or type instead.");
    } else if (e.error === "network" && ++networkErrors >= 3) {
      networkErrors = 0;
      if (setup.whisper) {
        wanted = false;
        Ears = WhisperEars();
        rest();
      } else turnMicOff("This browser's speech service can't be reached. Use Chrome or Edge, or type instead.");
    }
  };
  rec.onresult = e => {
    if (!wanted) return;
    networkErrors = 0;
    let heard = "", final = false;
    for (let i = e.resultIndex; i < e.results.length; i++) {
      heard += e.results[i][0].transcript;
      final = e.results[i].isFinal;
    }
    heard = heard.trim();
    const wake = heard.match(WAKE);
    if (state === "standby") {
      if (!wake) return;
      listenNow(COMMAND_WAIT);
      chime();
    }
    if (state !== "listening") return;
    const command = wake ? heard.slice(wake.index + wake[0].length).trim() : heard;
    $("caption").textContent = command;
    if (command) sleepAfter(COMMAND_WAIT);
    if (!final || !command) return;
    STOP.test(command) ? rest() : ask(command);
  };
  return {
    kind: "browser",
    start() { rec.lang = setup.language; wanted = true; begin(); },
    stop() { wanted = false; rec.abort(); },
  };
};

// Other browsers: record until a pause, then send to Whisper. Press the reactor to talk.
const WhisperEars = () => {
  let recorder = null, watch = 0;
  return {
    kind: "whisper",
    start() {
      if (state !== "listening" || !micStream || recorder) return;
      const chunks = [], levels = new Uint8Array(micAnalyser.fftSize), began = Date.now();
      let lastSound = Date.now(), heardSpeech = false;
      const mine = recorder = new MediaRecorder(micStream);
      recorder.ondataavailable = e => chunks.push(e.data);
      recorder.onstop = async () => {
        clearInterval(watch);
        const cancelled = recorder !== mine;
        recorder = null;
        if (cancelled) return;
        if (!heardSpeech) return rest();
        setState("thinking", "Making out what you said");
        try {
          const form = new FormData();
          form.append("audio", new Blob(chunks, { type: mine.mimeType }), mine.mimeType.includes("mp4") ? "speech.mp4" : mine.mimeType.includes("ogg") ? "speech.ogg" : "speech.webm");
          const { text } = await (await api("/api/transcribe", { method: "POST", body: form })).json();
          setState("standby");
          text ? ask(text) : rest();
        } catch (e) {
          addEntry("jarvis problem", e.message);
          rest();
        }
      };
      recorder.start();
      watch = setInterval(() => {
        micAnalyser.getByteTimeDomainData(levels);
        if (Math.max(...levels) > 142) { lastSound = Date.now(); heardSpeech = true; }
        const quiet = Date.now() - lastSound;
        if (quiet > (heardSpeech ? 1300 : 6000) || Date.now() - began > 30000) mine.state === "recording" && mine.stop();
      }, 100);
    },
    finish() { recorder?.state === "recording" && recorder.stop(); },
    stop() { const r = recorder; recorder = null; clearInterval(watch); if (r?.state === "recording") r.stop(); },
  };
};

let Ears = { kind: "none", start() {}, stop() {} };

function pauseEars() { clearTimeout(sleepTimer); Ears.stop(); }

function sleepAfter(ms) {
  clearTimeout(sleepTimer);
  sleepTimer = setTimeout(() => state === "listening" && rest(), ms);
}

function listenNow(wait) {
  $("caption").textContent = "";
  setState("listening");
  Ears.start();
  if (Ears.kind === "browser") sleepAfter(wait);
}

async function turnMicOn() {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition && !setup.whisper) {
    addEntry("jarvis problem", `This browser can't recognise speech. Open Jarvis in Chrome or Edge${setup.cloud ? "" : ", or add GROQ_API_KEY to .env"}. Typing works here.`);
    return false;
  }
  try {
    micStream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  } catch (e) {
    addEntry("jarvis problem", e.name === "NotFoundError" ? "No microphone found. Plug one in, or type instead."
      : "The microphone is blocked. Allow it from the icon beside the address bar, then press the reactor again.");
    return false;
  }
  micAnalyser = audioCtx.createAnalyser();
  micAnalyser.fftSize = 512;
  audioCtx.createMediaStreamSource(micStream).connect(micAnalyser);
  Ears = Recognition ? BrowserEars(Recognition) : WhisperEars();
  micOn = true;
  return true;
}

function turnMicOff(reason) {
  micOn = false;
  pauseEars();
  micStream?.getTracks().forEach(track => track.stop());
  micStream = micAnalyser = null;
  if (reason) addEntry("jarvis problem", reason);
  if (state === "listening" || state === "standby") rest();
  $("mic-off").hidden = true;
}

// ---------- controls ----------

function wakeAudio() {
  audioCtx ||= new AudioContext();
  audioCtx.resume();
}

// The last line of the opening speech. Add your own here.
const OPENERS = [
  "Tell me, what shall we cook today?",
  "Tell me, sir, what's on the menu today?",
  "Tell me, what problem are we solving today?",
  "Everything is ready to cook. Where do we begin?",
  "Tell me, what shall we build today?",
  "Give me something difficult, sir. I've been idle far too long.",
  "Tell me the problem, and consider it half solved.",
  "Shall we start with something easy, or something impossible?",
  "The workshop is yours, sir. What needs fixing?",
  "Tell me, which idea are we bringing to life today?",
];

function pickOpener() {
  let last = -1;
  try { last = Number(localStorage.getItem("opener") ?? -1); } catch { /* storage is blocked */ }
  let i;
  do i = Math.floor(Math.random() * OPENERS.length); while (i === last);
  try { localStorage.setItem("opener", i); } catch { /* storage is blocked */ }
  return OPENERS[i];
}

const outside = temp => temp <= 18 ? "Really cold outside" : temp <= 25 ? "Quite pleasant outside." : temp <= 33 ? "Rather warm outside." : "Really hot outside.";

// The opening speech. Every status line says something that is really the case.
function greeting() {
  const hour = new Date().getHours();
  const part = hour < 5 ? "Working late" : hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  const lines = [`${part}, sir.`];
  if (setup.brains.length) lines.push("All systems are online");
  else lines.push(setup.cloud ? "My instant commands are ready." : "My instant commands are ready. Add an AI key to the .env file and I can answer anything.");
  lines.push(`${micOn ? "Microphone ready. " : ""}Reactor stable.`);
  if (weatherNow) lines.push(`It's ${weatherNow.temp} degrees in ${weatherNow.city}, with ${weatherNow.sky}. ${outside(weatherNow.temp)}`);
  if (upcoming) lines.push(`You have ${upcoming} reminder${upcoming === 1 ? "" : "s"} coming up.`);
  lines.push(pickOpener());
  return lines.join("\n");
}

let starting = false;
async function pressReactor() {
  wakeAudio();
  if (starting || state === "thinking") return;
  if (state === "speaking") return stopSpeaking();
  if (state === "listening") return Ears.finish ? Ears.finish() : rest();
  if (micOn) { pauseEars(); chime(); return listenNow(COMMAND_WAIT); }
  starting = true;
  const first = state === "off";
  try {
    await turnMicOn();
    if (first) {
      await Promise.race([weatherLoaded, new Promise(resolve => setTimeout(resolve, 1500))]);
      const line = greeting(), ignition = Hud.play();
      Reactor.holdFor(ignition);
      if (spoken) Hud.sound(audioCtx, ignition);
      addEntry("jarvis", line);
      await speak(line);
    }
  } finally { starting = false; }
  if (!first && micOn) listenNow(COMMAND_WAIT);
  else rest();
}

$("reactor").addEventListener("click", pressReactor);
$("mic-off").addEventListener("click", () => turnMicOff());
$("voice").addEventListener("click", () => {
  spoken = !spoken;
  $("voice").setAttribute("aria-pressed", spoken);
  $("voice").textContent = `Spoken replies ${spoken ? "on" : "off"}`;
  if (!spoken) stopSpeaking();
});
$("form").addEventListener("submit", e => {
  e.preventDefault();
  if (state === "thinking" || !$("text").value.trim()) return;
  wakeAudio();
  ask($("text").value);
  $("text").value = "";
});
$("ideas").addEventListener("click", e => {
  if (e.target.tagName !== "BUTTON") return;
  wakeAudio();
  ask(e.target.textContent);
});
addEventListener("keydown", e => {
  if (e.key !== "Escape") return;
  if (state === "speaking") stopSpeaking();
  else if (state === "listening") rest();
});

// ---------- live readings ----------

// Online there is no computer to measure, and this browser watches its own reminders.
function visitorStatus() {
  const due = state === "thinking" ? [] : saved.reminders.filter(r => new Date(r.due) <= new Date());
  if (due.length) save(saved.notes, saved.reminders.filter(r => !due.includes(r)));
  return { cpu: null, memory: null, battery: null, due, reminders: saved.reminders };
}

async function refresh() {
  try {
    const s = setup.cloud ? visitorStatus() : await (await api("/api/status")).json();
    Reactor.setStats(s);
    upcoming = s.reminders.length;
    $("cpu").parentElement.hidden = $("memory").parentElement.hidden = s.cpu === null;
    $("cpu").textContent = `${s.cpu}%`;
    $("memory").textContent = `${s.memory}%`;
    $("battery-box").hidden = s.battery === null;
    $("battery").textContent = `${s.battery}%${s.charging ? ", charging" : ""}`;
    const next = s.reminders[0];
    $("next").textContent = next ? `${new Date(next.due).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}, ${next.text}` : "None";
    reminderQueue.push(...s.due);
    if (reminderQueue.length && !starting && ["off", "standby", "listening"].includes(state)) announceReminder();
  } catch { $("cpu").textContent = $("memory").textContent = "–"; }
  setTimeout(refresh, 3000);
}

async function showWeather() {
  try {
    const w = weatherNow = await (await api("/api/weather")).json();
    $("weather").textContent = `${w.temp}° in ${w.city}, ${w.sky}`;
  } catch { weatherNow = null; $("weather").textContent = ""; }
  setTimeout(showWeather, 15 * 60 * 1000);
}

(async () => {
  try { setup = await (await api("/api/setup")).json(); } catch (e) { addEntry("jarvis problem", e.message); }
  $("owner-name").textContent = setup.user;
  refresh();
  weatherLoaded = showWeather();
})();
