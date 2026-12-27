import os
import json
import time
import random
import sqlite3
from datetime import date, datetime, timedelta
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

LANG_NAMES = {"hi-IN": "Hindi", "kn-IN": "Kannada", "en-IN": "English", "ta-IN": "Tamil",
              "te-IN": "Telugu", "mr-IN": "Marathi", "bn-IN": "Bengali", "gu-IN": "Gujarati",
              "ml-IN": "Malayalam", "pa-IN": "Punjabi", "od-IN": "Odia"}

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
- reply: 1 or 2 short sentences confirming what you logged, speaking to the person as "you", in the same language the person used"""

BRIEF_PROMPT = """You write a short spoken morning brief for a personal assistant app called Daytally.
Write it in {language}. About 70 to 90 words, around 40 seconds when read aloud.
Use ONLY the facts given. Do not invent any numbers.
Order: yesterday's numbers, streaks, money left against the limit, and end with the first task for today, all in {language}.
If no task is set, suggest one small first step based on the facts.
Warm and encouraging, like a friend. Plain text only: no emojis, no bullet points, no markdown."""

CATEGORY_PROMPT = """You sort bank transactions into spending categories.
Categories: food delivery, groceries, travel, rent, shopping, subscriptions, bills, health, other
Reply with ONLY a JSON object that maps each line number to a category, like {"0":"rent","1":"food delivery"}."""

TIP_PROMPT = """You are a friendly money coach. Based on this month's spending, give ONE concrete saving
suggestion in 2 short sentences, with a rupee amount, for example cancelling an unused subscription
or cutting late-night food orders. Use only the numbers given. Plain English, no emojis, no markdown."""

# what Document AI should pull out of a statement PDF
STATEMENT_SCHEMA = {
    "type": "object",
    "properties": {
        "transactions": {
            "type": "array",
            "description": "Every transaction in the statement, in date order, across all pages",
            "items": {
                "type": "object",
                "properties": {
                    "date": {"type": "string", "description": "Transaction date, as YYYY-MM-DD"},
                    "description": {"type": "string", "description": "Narration or description"},
                    "debit": {"type": "number", "description": "Withdrawal amount, in INR, digits only; 0 if none"},
                    "credit": {"type": "number", "description": "Deposit amount, in INR, digits only; 0 if none"},
                },
            },
        },
    },
}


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


def seed_demo():
    """Fills the last 14 days with sample data when there are no entries yet (for the live demo)."""
    conn = get_db()
    if conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0] > 0:
        conn.close()
        return
    random.seed(7)
    for i in range(1, 15):
        d = (date.today() - timedelta(days=i)).isoformat()
        food = random.choice([0, 120, 180, 250, 340])
        if food:
            conn.execute("INSERT INTO entries(user_id, date, kind, category, amount, note, source) VALUES(1, ?, 'spend', 'food delivery', ?, 'Swiggy', 'voice')", (d, food))
        conn.execute("INSERT INTO entries(user_id, date, kind, category, amount, note, source) VALUES(1, ?, 'spend', 'travel', ?, 'auto', 'voice')", (d, random.choice([40, 60, 80])))
        if i % 4 == 0:
            conn.execute("INSERT INTO entries(user_id, date, kind, category, amount, note, source) VALUES(1, ?, 'spend', 'groceries', 450, 'BigBasket', 'voice')", (d,))
        conn.execute("INSERT INTO entries(user_id, date, kind, category, amount, source) VALUES(1, ?, 'habit', 'gym', ?, 'voice')", (d, 0 if i % 3 == 0 else 1))
        conn.execute("INSERT INTO entries(user_id, date, kind, hours, source) VALUES(1, ?, 'study', ?, 'voice')", (d, random.choice([1, 1.5, 2, 2.5])))
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    conn.execute("INSERT INTO entries(user_id, date, kind, note, source) VALUES(1, ?, 'task', 'gym at 7 AM', 'voice')", (yesterday,))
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


# ---------- numbers (Python does the maths, not the LLM) ----------

def get_streak(conn, kind, category=None):
    if category:
        rows = conn.execute("SELECT DISTINCT date FROM entries WHERE user_id=1 AND kind=? AND category=? AND amount=1",
                            (kind, category)).fetchall()
    else:
        rows = conn.execute("SELECT DISTINCT date FROM entries WHERE user_id=1 AND kind=? AND hours>0",
                            (kind,)).fetchall()
    dates = {r["date"] for r in rows}
    day = date.today()
    if day.isoformat() not in dates:      # today not logged yet -> count from yesterday
        day -= timedelta(days=1)
    count = 0
    while day.isoformat() in dates:
        count += 1
        day -= timedelta(days=1)
    return count


def get_stats(conn):
    user = conn.execute("SELECT * FROM users WHERE id=1").fetchone()
    month_start = date.today().replace(day=1).isoformat()
    rows = conn.execute("""SELECT category, SUM(amount) AS total FROM entries
                           WHERE user_id=1 AND kind='spend' AND date>=?
                           GROUP BY category ORDER BY total DESC""", (month_start,)).fetchall()
    categories = {r["category"]: r["total"] for r in rows}
    food = categories.get("food delivery", 0)
    habit_names = [r["category"] for r in conn.execute(
        "SELECT DISTINCT category FROM entries WHERE user_id=1 AND kind='habit' AND category!=''")]
    streaks = {name: get_streak(conn, "habit", name) for name in habit_names}
    streaks["study"] = get_streak(conn, "study")
    return {
        "user": user,
        "categories": categories,
        "month_total": sum(categories.values()),
        "monthly_limit": user["monthly_limit"],
        "food_spent": food,
        "food_limit": user["food_limit"],
        "food_left": user["food_limit"] - food,
        "food_percent": min(100, round(food * 100 / user["food_limit"])) if user["food_limit"] else 0,
        "streaks": streaks,
    }


def brief_facts(conn, stats):
    y = (date.today() - timedelta(days=1)).isoformat()
    spent = conn.execute("SELECT COALESCE(SUM(amount),0) FROM entries WHERE user_id=1 AND kind='spend' AND date=?", (y,)).fetchone()[0]
    study = conn.execute("SELECT COALESCE(SUM(hours),0) FROM entries WHERE user_id=1 AND kind='study' AND date=?", (y,)).fetchone()[0]
    habits = conn.execute("SELECT category, amount FROM entries WHERE user_id=1 AND kind='habit' AND date=?", (y,)).fetchall()
    task = conn.execute("SELECT note FROM entries WHERE user_id=1 AND kind='task' AND date=? ORDER BY id DESC LIMIT 1", (y,)).fetchone()

    facts = [f"Yesterday's spending: ₹{spent:.0f}", f"Yesterday's study: {study:g} hours"]
    for h in habits:
        facts.append(f"{h['category']} yesterday: {'done' if h['amount'] == 1 else 'missed'}")
    for name, days in stats["streaks"].items():
        if days > 0:
            facts.append(f"{name} streak: {days} days")
        if stats["food_left"] >= 0:
        facts.append(f"Food delivery left this month: ₹{stats['food_left']:.0f} of ₹{stats['food_limit']}")
    else:
        facts.append(f"Food delivery is OVER this month's ₹{stats['food_limit']} limit by ₹{-stats['food_left']:.0f}")
    facts.append(f"First task today: {task['note'] if task else 'none set'}")
    return facts


# ---------- Sarvam helpers ----------

def speech_to_text(path):
    """Saaras: audio file -> (text, detected language)"""
    with open(path, "rb") as f:
        result = client.speech_to_text.transcribe(file=f, model="saaras:v4", mode="transcribe")
    return result.transcript, result.language_code


def ask_json(system_prompt, text):
    """Sarvam 105B: returns the JSON object in its reply. Tries twice if the JSON is broken."""
    for attempt in range(2):
        response = client.chat.completions_v2(
            model="sarvam-105b",
            messages=[
                {"role": "system", "content": system_prompt},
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


def ask_text(system_prompt, text):
    """Sarvam 105B: returns plain text."""
    response = client.chat.completions_v2(
        model="sarvam-105b",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text},
        ],
    )
    return response.choices[0].message.content.strip()


def check_impulse(spends, transcript, stats):
    """Sarvam Prism: probability that each spend is an impulse spend. Returns warnings above 60%."""
    if not spends:
        return []
    state = (f"Daily check-in: {transcript}\n"
             f"Time now: {datetime.now():%H:%M}\n"
             f"Food delivery this month: ₹{stats['food_spent']:.0f} of a ₹{stats['food_limit']} limit.\n"
             f"Total spend this month: ₹{stats['month_total']:.0f} of a ₹{stats['monthly_limit']} budget.")
    questions = {}
    for i, s in enumerate(spends):
        questions[f"s{i}"] = {
            "type": "noul",
            "instructions": f"Is the ₹{s.get('amount', 0)} spend on {s.get('category', 'other')} ({s.get('note', '')}) an impulse spend?",
            "criteria": {
                "true": "Avoidable or impulsive, such as late-night food orders or unplanned shopping, especially close to the limit",
                "false": "Necessary or planned, such as rent, bills, groceries or travel to work",
            },
        }
    try:
        response = client.decisions.create(model="sarvam-prism", state=state, questions=questions)
    except Exception as e:
        print("Prism error:", e)
        return []
    warnings = []
    for i, s in enumerate(spends):
        p = response.answers[f"s{i}"].noul
        if p >= 0.6:
            warnings.append({"amount": s.get("amount", 0), "category": s.get("category", "other"),
                             "note": s.get("note", ""), "probability": round(p * 100)})
    return warnings


def translate(text, lang):
    """Mayura / Sarvam Translate: English -> user's language."""
    if not text or lang == "en-IN":
        return text
    try:
        response = client.text.translate(
            input=text,
            source_language_code="en-IN",
            target_language_code=lang,
            speaker_gender="Female",
        )
        return response.translated_text
    except Exception as e:
        print("Translate error:", e)
        return text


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


# ---------- statement import ----------

def read_statement(path):
    """Document AI: statement PDF -> list of transactions (or None if it fails)."""
    with open(path, "rb") as f:
        job = client.doc_ai.extract(
            file=[("statement.pdf", f, "application/pdf")],
            schema=json.dumps(STATEMENT_SCHEMA),
            language="en-IN",
            output_format="json",
            mode="basic",
        )
    for _ in range(30):                       # wait up to ~150 seconds
        status = client.doc_ai.get_status(job_id=job.job_id).status
        if status in ("completed", "partially_completed"):
            break
        if status in ("failed", "rejected", "cancelled"):
            print("Document AI job ended:", status)
            return None
        time.sleep(5)
    else:
        print("Document AI job timed out")
        return None

    result = client.doc_ai.get_results(job_id=job.job_id).result
    if isinstance(result, str):
        result = json.loads(result)
    return result.get("transactions") or []


def categorize(descriptions):
    """Sarvam 105B: one category per transaction description."""
    lines = "\n".join(f"{i}: {d}" for i, d in enumerate(descriptions))
    data = ask_json(CATEGORY_PROMPT, lines) or {}
    return [data.get(str(i), "other") for i in range(len(descriptions))]


def import_statement(transactions):
    """Statement rows replace spoken spends for the same dates, so nothing is counted twice."""
    spends = [t for t in transactions if (t.get("debit") or 0) > 0 and t.get("date")]
    if not spends:
        return None
    categories = categorize([t.get("description", "") for t in spends])
    first = min(t["date"] for t in spends)
    last = max(t["date"] for t in spends)

    conn = get_db()
    voice = conn.execute("""SELECT date, amount FROM entries WHERE user_id=1 AND kind='spend'
                            AND source='voice' AND date BETWEEN ? AND ?""", (first, last)).fetchall()
    # a statement spend is "missed" if nothing spoken on that day had the same amount
    missed = 0
    for t in spends:
        if not any(v["date"] == t["date"] and abs(v["amount"] - t["debit"]) <= 1 for v in voice):
            missed += 1

    # replace spoken (and any earlier imported) spends in this period with the real figures
    conn.execute("""DELETE FROM entries WHERE user_id=1 AND kind='spend'
                    AND source IN ('voice', 'statement') AND date BETWEEN ? AND ?""", (first, last))
    for t, cat in zip(spends, categories):
        conn.execute("INSERT INTO entries(user_id, date, kind, category, amount, note, source) VALUES(1, ?, 'spend', ?, ?, ?, 'statement')",
                     (t["date"], cat, t["debit"], (t.get("description") or "")[:60]))
    conn.commit()
    conn.close()
    return {"found": len(spends), "missed": missed, "replaced": len(voice), "first": first, "last": last}


def saving_tip(conn, stats):
    """Sarvam 105B: one concrete saving suggestion from this month's numbers."""
    month_start = date.today().replace(day=1).isoformat()
    subs = conn.execute("""SELECT note, amount FROM entries WHERE user_id=1 AND kind='spend'
                           AND category='subscriptions' AND date>=?""", (month_start,)).fetchall()
    facts = [f"{cat}: ₹{total:.0f}" for cat, total in stats["categories"].items()]
    facts.append(f"Food delivery limit: ₹{stats['food_limit']}")
    for s in subs:
        facts.append(f"Subscription: {s['note']} ₹{s['amount']:.0f}")
    return ask_text(TIP_PROMPT, "\n".join(facts))


# ---------- pages ----------

@app.route("/")
def home():
    conn = get_db()
    stats = get_stats(conn)
    entries = conn.execute("SELECT * FROM entries WHERE user_id=1 AND date=? ORDER BY id",
                           (date.today().isoformat(),)).fetchall()
    conn.close()
    return render_template("index.html", stats=stats, user=stats["user"], entries=entries)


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
    lang = lang or "en-IN"

    if not transcript or not transcript.strip():
        return jsonify({"error": "I couldn't hear anything. Please try again."}), 400

    data = extract_records = ask_json(SYSTEM_PROMPT, transcript)
    if data is None:
        return jsonify({"error": "Sorry, I couldn't understand that. Please try again."}), 500

    save_records(data)

    conn = get_db()
    stats = get_stats(conn)
    conn.close()
    warnings = check_impulse(data.get("spends", []), transcript, stats)

    # warning is written in English, then Mayura translates it into the user's language
    warning_text = ""
    if warnings:
        w = warnings[0]
        if stats["food_left"] >= 0:
            left = f"You have {stats['food_left']:.0f} rupees left for food delivery this month."
        else:
            left = f"You are {-stats['food_left']:.0f} rupees over your food delivery limit this month."
        warning_text = f"Careful: the {w['amount']:.0f} rupee {w['category']} spend looks like an impulse spend. {left}"
        warning_text = translate(warning_text, lang)

    reply = data.get("reply") or "Logged."
    audio = text_to_speech((reply + " " + warning_text).strip(), lang)

    return jsonify({"transcript": transcript, "language": lang, "records": data,
                    "reply": reply, "warning_text": warning_text, "audio": audio,
                    "warnings": warnings,
                    "food_spent": round(stats["food_spent"]), "food_limit": stats["food_limit"]})


@app.route("/brief")
def brief():
    conn = get_db()
    stats = get_stats(conn)
    facts = brief_facts(conn, stats)
    conn.close()

    lang = request.args.get("lang", stats["user"]["language"])
    prompt = BRIEF_PROMPT.format(language=LANG_NAMES.get(lang, "English"))
    text = ask_text(prompt, "\n".join(facts))
    audio = text_to_speech(text, lang)
    return render_template("brief.html", facts=facts, text=text, audio=audio,
                           lang=lang, languages=LANG_NAMES)


@app.route("/statement", methods=["GET", "POST"])
def statement():
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=1").fetchone()
    conn.close()
    lang = request.form.get("lang", user["language"])
    page = {"languages": LANG_NAMES, "lang": lang, "result": None, "error": None}

    if request.method == "GET":
        return render_template("statement.html", **page)

    file = request.files.get("pdf")
    if not file or not file.filename.lower().endswith(".pdf"):
        page["error"] = "Please choose a PDF file."
        return render_template("statement.html", **page)

    file.save("statement.pdf")
    transactions = read_statement("statement.pdf")
    result = import_statement(transactions or [])
    if result is None:
        page["error"] = "I couldn't read any spends from this PDF. Try another statement."
        return render_template("statement.html", **page)

    conn = get_db()
    stats = get_stats(conn)
    tip_en = saving_tip(conn, stats)
    conn.close()
    tip = translate(tip_en, lang)

    page.update(result=result, stats=stats, tip_en=tip_en, tip=tip,
                audio=text_to_speech(tip, lang))
    return render_template("statement.html", **page)


# runs on start-up, both locally and on Render (gunicorn doesn't run the __main__ block)
create_tables()
seed_demo()

if __name__ == "__main__":
    app.run(debug=True)