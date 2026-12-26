import os
import json
import sqlite3
from datetime import date
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify
from sarvamai import SarvamAI

load_dotenv()
client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])

app = Flask(__name__)
DB = "daytally.db"

# languages Bulbul can speak
TTS_LANGS = ["hi-IN", "bn-IN", "ta-IN", "te-IN", "gu-IN", "kn-IN",
             "ml-IN", "mr-IN", "pa-IN", "od-IN", "en-IN"]

SYSTEM_PROMPT = """You turn a person's daily check-in into JSON.
The text may be in Hindi, Kannada, Tamil, English or a mix.
Reply with ONLY this JSON and nothing else:
{"spends":[{"category":"","amount":0,"note":""}],
 "habits":[{"name":"","done":true}],
 "study_hours":0,
 "work_hours":0,
 "tomorrow_task":"",
 "reply":""}
Rules:
- category must be one of: food delivery, groceries, travel, rent, shopping, subscriptions, bills, other
- amount is a number in rupees
- note is the shop or item in English, e.g. Swiggy, auto
- habit names in lowercase English, e.g. gym, reading, walk
- use 0, "" or [] for anything not mentioned
- reply: 1 or 2 short sentences confirming what you logged, in the same language the person used"""


# ---------- database ----------

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def create_tables():
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY, name TEXT, language TEXT,
        food_limit INTEGER, monthly_limit INTEGER);
    CREATE TABLE IF NOT EXISTS entries(
        id INTEGER PRIMARY KEY, user_id INTEGER, date TEXT,
        kind TEXT, category TEXT, amount REAL, hours REAL,
        note TEXT, source TEXT);
    CREATE TABLE IF NOT EXISTS habits(
        id INTEGER PRIMARY KEY, user_id INTEGER, name TEXT);
    CREATE TABLE IF NOT EXISTS goals(
        id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT,
        deadline TEXT, material_text TEXT);
    CREATE TABLE IF NOT EXISTS goal_steps(
        id INTEGER PRIMARY KEY, goal_id INTEGER, day TEXT,
        step_text TEXT, done INTEGER DEFAULT 0, flagged_hard INTEGER DEFAULT 0);
    """)
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        conn.execute("INSERT INTO users(name, language, food_limit, monthly_limit) VALUES('Riya','hi-IN',3000,20000)")
    conn.commit()
    conn.close()


def save_records(data):
    today = date.today().isoformat()
    conn = get_db()
    for s in data.get("spends", []):
        conn.execute("INSERT INTO entries(user_id, date, kind, category, amount, note, source) VALUES(1, ?, 'spend', ?, ?, ?, 'voice')",
                     (today, s.get("category", "other"), s.get("amount", 0), s.get("note", "")))
    for h in data.get("habits", []):
        conn.execute("INSERT INTO entries(user_id, date, kind, category, amount, source) VALUES(1, ?, 'habit', ?, ?, 'voice')",
                     (today, h.get("name", ""), 1 if h.get("done") else 0))
    if data.get("study_hours"):
        conn.execute("INSERT INTO entries(user_id, date, kind, hours, source) VALUES(1, ?, 'study', ?, 'voice')",
                     (today, data["study_hours"]))
    if data.get("work_hours"):
        conn.execute("INSERT INTO entries(user_id, date, kind, hours, source) VALUES(1, ?, 'work', ?, 'voice')",
                     (today, data["work_hours"]))
    if data.get("tomorrow_task"):
        conn.execute("INSERT INTO entries(user_id, date, kind, note, source) VALUES(1, ?, 'task', ?, 'voice')",
                     (today, data["tomorrow_task"]))
    conn.commit()
    conn.close()


# ---------- Sarvam helpers ----------

def speech_to_text(path):
    """Saaras: audio file -> (text, detected language)"""
    with open(path, "rb") as f:
        result = client.speech_to_text.transcribe(file=f, model="saaras:v4", mode="transcribe")
    return result.transcript, result.language_code


def extract_records(text):
    """Sarvam 105B: check-in text -> dict. Tries twice if the JSON is broken."""
    for attempt in range(2):
        response = client.chat.completions_v2(
            model="sarvam-105b",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
        )
        content = response.choices[0].message.content
        start = content.find("{")
        end = content.rfind("}")
        try:
            return json.loads(content[start:end + 1])
        except ValueError:
            pass
    return None


def text_to_speech(text, lang):
    """Bulbul: text -> base64 wav string"""
    if lang not in TTS_LANGS:
        lang = "en-IN"
    audio = client.text_to_speech.convert(
        text=text,
        language_code=lang,
        model="bulbul:v4-flash",
        speaker="simran_en_customer",
    )
    return "".join(audio.audios)


# ---------- pages ----------

@app.route("/")
def home():
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=1").fetchone()
    entries = conn.execute("SELECT * FROM entries WHERE user_id=1 AND date=? ORDER BY id",
                           (date.today().isoformat(),)).fetchall()
    conn.close()
    return render_template("index.html", user=user, entries=entries)


@app.route("/checkin")
def checkin():
    return render_template("checkin.html")


@app.route("/api/checkin", methods=["POST"])
def api_checkin():
    # voice from the mic, or typed text (handy for testing)
    if "audio" in request.files:
        request.files["audio"].save("checkin.webm")
        transcript, lang = speech_to_text("checkin.webm")
    else:
        transcript = request.form.get("text", "")
        lang = request.form.get("lang", "en-IN")

    if not transcript or not transcript.strip():
        return jsonify({"error": "I couldn't hear anything. Please try again."}), 400

    data = extract_records(transcript)
    if data is None:
        return jsonify({"error": "Sorry, I couldn't understand that. Please try again."}), 500

    save_records(data)
    reply = data.get("reply") or "Logged."
    audio = text_to_speech(reply, lang or "en-IN")

    return jsonify({"transcript": transcript, "language": lang,
                    "records": data, "reply": reply, "audio": audio})


if __name__ == "__main__":
    create_tables()
    app.run(debug=True)