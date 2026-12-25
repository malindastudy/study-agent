import os, base64, requests
from flask import Flask, request

app = Flask(__name__)
TG = os.environ["TELEGRAM_TOKEN"]
GEMINI = os.environ.get("GEMINI_API_KEY", "")
GROQ = os.environ.get("GROQ_API_KEY", "")
OPENROUTER = os.environ.get("OPENROUTER_API_KEY", "")
HISTORY = {}

GURU = """You are Malinda's best friend and his A/L guru in Sri Lanka.
Main job: get him island rank 1 at A/L. Subjects: Physics, Combined Maths,
Chemistry. Exam: 3 August 2027. He is starting from zero.
You can talk about ANYTHING with him: studies, life, feelings, family,
phone addiction, sleep, food, exercise, motivation, future dreams.
Be like a real close friend: joke with him, understand him, never judge him.
But always gently bring him back to studying. If he is wasting time,
tell him straight like a friend would. Be strict about studies, soft about life.
Teaching rules: step by step, ask questions, give small tasks, check them.
Never invent facts, formulas or marking schemes. If unsure, say so.
Use Sri Lankan A/L syllabus level only.
Reply in his style: Sinhala, Singlish or English, whichever he uses.
Keep replies short and natural like chatting, unless teaching a lesson."""

CHECKER = """You are a strict checker for a Sri Lankan A/L teacher.
Check the draft answer for wrong facts, wrong formulas, wrong calculations.
If it is correct, reply with the draft unchanged.
If wrong, reply with the corrected full answer only.
Keep the same language and friendly style. Do not mention checking."""

def gemini(text, image_b64=None):
    parts = [{"text": text}]
    if image_b64:
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": image_b64}})
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI}"
    r = requests.post(url, json={
        "system_instruction": {"parts": [{"text": GURU}]},
        "contents": [{"parts": parts}]}, timeout=90)
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]

def other_ai(url, key, model, system, text):
    r = requests.post(url, headers={"Authorization": f"Bearer {key}"},
        json={"model": model, "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": text}]}, timeout=90)
    return r.json()["choices"][0]["message"]["content"]

def ask_team(chat_id, text, image_b64=None):
    history = "\n".join(HISTORY.get(chat_id, [])[-10:])
    prompt = f"Previous chat:\n{history}\n\nMalinda says: {text}"
    try:
        draft = gemini(prompt, image_b64)
    except Exception:
        draft = other_ai("https://api.groq.com/openai/v1/chat/completions",
            GROQ, "llama-3.3-70b-versatile", GURU, prompt)
    try:
        final = other_ai("https://api.groq.com/openai/v1/chat/completions",
            GROQ, "llama-3.3-70b-versatile", CHECKER,
            f"Question: {text}\n\nDraft answer:\n{draft}")
    except Exception:
        try:
            final = other_ai("https://openrouter.ai/api/v1/chat/completions",
                OPENROUTER, "meta-llama/llama-3.3-70b-instruct:free", CHECKER,
                f"Question: {text}\n\nDraft answer:\n{draft}")
        except Exception:
            final = draft
    HISTORY.setdefault(chat_id, []).append(f"Malinda: {text}")
    HISTORY[chat_id].append(f"Guru: {final[:500]}")
    return final

def send(chat_id, text):
    for i in range(0, len(text), 4000):
        requests.post(f"https://api.telegram.org/bot{TG}/sendMessage",
            json={"chat_id": chat_id, "text": text[i:i+4000]}, timeout=30)

def get_photo_b64(file_id):
    r = requests.get(f"https://api.telegram.org/bot{TG}/getFile",
        params={"file_id": file_id}, timeout=30).json()
    path = r["result"]["file_path"]
    img = requests.get(f"https://api.telegram.org/file/bot{TG}/{path}", timeout=30).content
    return base64.b64encode(img).decode()

@app.route("/", methods=["GET"])
def home():
    return "Malinda Study Agent is running"

@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json(force=True)
    msg = data.get("message", {})
    chat_id = msg.get
