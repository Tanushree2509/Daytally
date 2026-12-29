import os
import json
import time
import random
import sqlite3
import httpx
from datetime import date, datetime, timedelta
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify, redirect
from sarvamai import SarvamAI

load_dotenv()
client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])

app = Flask(__name__)
DB = "daytally.db"

# Daytally Buddy, the voice agent built in Sarvam Voice Agents (Samvaad)
AGENT_ORG = "01a2a75c-a72f-7f5a-9ae8-cdc8bc49c5ad"
AGENT_WORKSPACE = "01a2a75c-a737-7b45-945e-85e9bebfb678"
AGENT_APP = "Conversatio-a86bd413-430e"
AGENT_URL_PATH = f"orgs/{AGENT_ORG}/workspaces/{AGENT_WORKSPACE}/apps/{AGENT_APP}/url"
agent_calls = {}  # ip -> times a call was started, for a simple rate limit

# languages Bulbul can speak
TTS_LANGS = ["hi-IN", "bn-IN", "ta-IN", "te-IN", "gu-IN", "kn-IN",
             "ml-IN", "mr-IN", "pa-IN", "od-IN", "en-IN"]

LANG_NAMES = {"hi-IN": "Hindi", "kn-IN": "Kannada", "en-IN": "English", "ta-IN": "Tamil",
              "te-IN": "Telugu", "mr-IN": "Marathi", "bn-IN": "Bengali", "gu-IN": "Gujarati",
              "ml-IN": "Malayalam", "pa-IN": "Punjabi", "od-IN": "Odia"}

# shown in the language menus: English + all 10 Indian languages that Saaras, Bulbul and Mayura share
LANG_LABELS = {"en-IN": "English",
               "hi-IN": "हिन्दी · Hindi",
               "bn-IN": "বাংলা · Bengali",
               "gu-IN": "ગુજરાતી · Gujarati",
               "kn-IN": "ಕನ್ನಡ · Kannada",
               "ml-IN": "മലയാളം · Malayalam",
               "mr-IN": "मराठी · Marathi",
               "od-IN": "ଓଡ଼ିଆ · Odia",
               "pa-IN": "ਪੰਜਾਬੀ · Punjabi",
               "ta-IN": "தமிழ் · Tamil",
               "te-IN": "తెలుగు · Telugu"}

# example check-ins for the typed test box, one per language
SAMPLES = {"hi-IN": "Aaj raat 11 baje Swiggy pe 340 gaye, auto 60, gym nahi gayi, do ghante padhai ki. Kal subah 7 baje gym jaana hai.",
           "en-IN": "Spent 340 rupees on a Swiggy order at 11 tonight, 60 on an auto, skipped the gym and studied for 2 hours.",
           "bn-IN": "আজ খাবারে ২০০ টাকা খরচ করেছি, জিমে গিয়েছিলাম আর ২ ঘণ্টা পড়াশোনা করেছি।",
           "gu-IN": "આજે જમવા પર 200 રૂપિયા ખર્ચ્યા, જીમ ગઈ અને 2 કલાક અભ્યાસ કર્યો.",
           "kn-IN": "ಇವತ್ತು ಊಟಕ್ಕೆ 200 ರೂಪಾಯಿ ಖರ್ಚು ಮಾಡಿದೆ, ಜಿಮ್‌ಗೆ ಹೋದೆ, 2 ಗಂಟೆ ಓದಿದೆ.",
           "ml-IN": "ഇന്ന് ഭക്ഷണത്തിന് 200 രൂപ ചെലവാക്കി, ജിമ്മിൽ പോയി, 2 മണിക്കൂർ പഠിച്ചു.",
           "mr-IN": "आज जेवणावर 200 रुपये खर्च केले, जिमला गेले आणि 2 तास अभ्यास केला.",
           "od-IN": "ଆଜି ଖାଇବାରେ 200 ଟଙ୍କା ଖର୍ଚ୍ଚ କଲି, ଜିମ୍ ଗଲି ଏବଂ 2 ଘଣ୍ଟା ପଢ଼ିଲି।",
           "pa-IN": "ਅੱਜ ਖਾਣੇ 'ਤੇ 200 ਰੁਪਏ ਖਰਚੇ, ਜਿਮ ਗਈ ਅਤੇ 2 ਘੰਟੇ ਪੜ੍ਹਾਈ ਕੀਤੀ।",
           "ta-IN": "இன்று சாப்பாட்டுக்கு 200 ரூபாய் செலவு செய்தேன், ஜிம் போனேன், 2 மணி நேரம் படித்தேன்.",
           "te-IN": "ఈరోజు భోజనానికి 200 రూపాయలు ఖర్చు చేశాను, జిమ్‌కి వెళ్ళాను, 2 గంటలు చదివాను."}

SYSTEM_PROMPT = """You turn a person's daily check-in into JSON.
The text may be in any Indian language (Hindi, Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil, Telugu), English, or a mix.
Reply with ONLY this JSON and nothing else:
{"spends":[{"category":"","amount":0,"note":""}],
 "habits":[{"name":"","done":true}],
 "study_hours":0,
 "work_hours":0,
 "tomorrow_task":"",
 "steps_done":[],
 "steps_hard":[],
 "reply":""}
Rules:
- category must be one of: food delivery, groceries, travel, rent, shopping, subscriptions, bills, other
- amount is a number in rupees
- note is the shop or item in English, e.g. Swiggy, auto
- habit names in lowercase English, e.g. gym, reading, walk
- use 0, "" or [] for anything not mentioned
- steps_done: ids of today's goal steps (listed after the check-in, if any) that the person says they finished
- steps_hard: ids of those steps the person found hard or only partly finished
- reply: 1 or 2 short sentences confirming what you logged, speaking to the person as "you", in the same language the person used"""

BRIEF_PROMPT = """You write a short spoken morning brief for a personal assistant app called Daytally.
Write it in {language}. About 80 to 110 words, around 45 seconds when read aloud.
Use ONLY the facts given. Do not invent any numbers.
Order: yesterday's numbers, streaks, money left against the limit, and end with the first task for today, all in {language}.
If there is a goal step for today, say it clearly. If a goal is behind schedule, warn gently and suggest adding a little time each day.
If no task is set, suggest one small first step based on the facts.
Warm and encouraging, like a friend. Plain text only: no emojis, no bullet points, no markdown."""

CATEGORY_PROMPT = """You sort bank transactions into spending categories.
Categories: food delivery, groceries, travel, rent, shopping, subscriptions, bills, health, other
Reply with ONLY a JSON object that maps each line number to a category, like {"0":"rent","1":"food delivery"}."""

TIP_PROMPT = """You are a friendly money coach. Based on this month's spending, give ONE concrete saving
suggestion in 2 short sentences, with a rupee amount, for example cancelling an unused subscription
or cutting late-night food orders. Use only the numbers given. Plain English, no emojis, no markdown."""

PLAN_PROMPT = """You are a coach who turns a goal into a day-by-day plan.
Make exactly {days} daily steps, in order, that finish the goal by the last day.
Each step must be small and concrete, doable in about {minutes} minutes,
e.g. "Read chapter 4, pages 60-90" or "Leg day: squats 3x10, lunges 3x10".
Use the material if it is given. Write the steps in English.
Reply with ONLY JSON like {{"steps": ["step for day 1", "step for day 2"]}}"""

QUIZ_PROMPT = """Write 3 short quiz questions that check what a person learned in this study step.
Each question must be answerable in one spoken sentence.
Write the questions and the answers in {language}.
Reply with ONLY JSON like {{"questions": [{{"q": "question", "a": "short correct answer"}}]}}"""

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
    CREATE TABLE IF NOT EXISTS settings(
        key TEXT PRIMARY KEY, value TEXT);
    """)
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        conn.execute("INSERT INTO users(name, language, food_limit, monthly_limit) VALUES('Riya','hi-IN',3000,20000)")
    conn.commit()
    conn.close()


def get_setting(key):
    conn = get_db()
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else None


def set_setting(key, value):
    conn = get_db()
    if value is None:
        conn.execute("DELETE FROM settings WHERE key=?", (key,))
    else:
        conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES(?, ?)", (key, value))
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


def seed_demo_goal():
    """Adds a sample study goal when there are no goals yet (for the live demo)."""
    conn = get_db()
    if conn.execute("SELECT COUNT(*) FROM goals").fetchone()[0] > 0:
        conn.close()
        return
    steps = ["Sample spaces, events and basic probability",
             "Addition rule and complementary events",
             "Conditional probability",
             "Multiplication rule and independent events",
             "Bayes' theorem with 5 examples",
             "Permutations and combinations",
             "Random variables and expected value",
             "Binomial distribution",
             "Revision: solve 10 mixed practice questions",
             "Mock test: 20 questions in 40 minutes"]
    today = date.today()
    cur = conn.execute("INSERT INTO goals(user_id, title, deadline, material_text) VALUES(1, ?, ?, ?)",
                       ("Finish the probability unit for my exam",
                        (today + timedelta(days=6)).isoformat(),
                        "Probability unit: " + ", ".join(steps)))
    # first 2 steps already done; 8 left but only 7 days to the deadline -> 1 day behind
    for i, step in enumerate(steps):
        day = (today + timedelta(days=i - 2)).isoformat()
        conn.execute("INSERT INTO goal_steps(goal_id, day, step_text, done) VALUES(?, ?, ?, ?)",
                     (cur.lastrowid, day, step, 1 if i < 2 else 0))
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
    for g in get_goals(conn):
        for s in g["today_steps"]:
            if not s["done"]:
                facts.append(f"Goal '{g['goal']['title']}': today's step: {s['step_text']}")
        if g["late_by"]:
            facts.append(f"Goal '{g['goal']['title']}': at this pace it will finish {g['late_by']} day{'s' if g['late_by'] > 1 else ''} after the deadline")
    facts.append(f"First task today: {task['note'] if task else 'none set'}")
    return facts


# ---------- goals ----------

def update_goal(conn, goal):
    """If steps were missed, move every unfinished step forward so the plan starts again today."""
    today = date.today().isoformat()
    missed = conn.execute("SELECT COUNT(*) FROM goal_steps WHERE goal_id=? AND done=0 AND day<?",
                          (goal["id"], today)).fetchone()[0]
    if missed:
        undone = conn.execute("SELECT id FROM goal_steps WHERE goal_id=? AND done=0 ORDER BY day, id",
                              (goal["id"],)).fetchall()
        for i, step in enumerate(undone):
            conn.execute("UPDATE goal_steps SET day=? WHERE id=?",
                         ((date.today() + timedelta(days=i)).isoformat(), step["id"]))
        conn.commit()


def get_goals(conn):
    """Every goal with its progress, today's steps, next steps and how late it is running."""
    today = date.today().isoformat()
    result = []
    for g in conn.execute("SELECT * FROM goals WHERE user_id=1 ORDER BY id").fetchall():
        update_goal(conn, g)
        done = conn.execute("SELECT COUNT(*) FROM goal_steps WHERE goal_id=? AND done=1", (g["id"],)).fetchone()[0]
        total = conn.execute("SELECT COUNT(*) FROM goal_steps WHERE goal_id=?", (g["id"],)).fetchone()[0]
        last = conn.execute("SELECT MAX(day) FROM goal_steps WHERE goal_id=? AND done=0", (g["id"],)).fetchone()[0]
        late_by = 0
        if last:
            late_by = max(0, (date.fromisoformat(last) - date.fromisoformat(g["deadline"])).days)
        result.append({
            "goal": g,
            "done": done,
            "total": total,
            "percent": round(done * 100 / total) if total else 0,
            "late_by": late_by,
            "today_steps": conn.execute("SELECT * FROM goal_steps WHERE goal_id=? AND day=? ORDER BY id",
                                        (g["id"], today)).fetchall(),
            "upcoming": conn.execute("SELECT * FROM goal_steps WHERE goal_id=? AND done=0 AND day>? ORDER BY day, id LIMIT 5",
                                     (g["id"], today)).fetchall(),
        })
    return result


def todays_steps(conn):
    """Unfinished goal steps planned for today, across all goals."""
    return conn.execute("""SELECT goal_steps.id, goal_steps.step_text, goals.title FROM goal_steps
                           JOIN goals ON goals.id = goal_steps.goal_id
                           WHERE goals.user_id=1 AND goal_steps.day=? AND goal_steps.done=0""",
                        (date.today().isoformat(),)).fetchall()


def to_ids(values):
    ids = []
    for v in values or []:
        try:
            ids.append(int(v))
        except (TypeError, ValueError):
            pass
    return ids


def save_goal_progress(data, allowed_ids):
    """Marks steps done from the check-in. Hard steps come back as a revision step 2 days later."""
    conn = get_db()
    for step_id in to_ids(data.get("steps_done")):
        if step_id in allowed_ids:
            conn.execute("UPDATE goal_steps SET done=1 WHERE id=?", (step_id,))
    for step_id in to_ids(data.get("steps_hard")):
        if step_id in allowed_ids:
            step = conn.execute("SELECT * FROM goal_steps WHERE id=?", (step_id,)).fetchone()
            conn.execute("UPDATE goal_steps SET done=1, flagged_hard=1 WHERE id=?", (step_id,))
            conn.execute("INSERT INTO goal_steps(goal_id, day, step_text) VALUES(?, ?, ?)",
                         (step["goal_id"], (date.today() + timedelta(days=2)).isoformat(),
                          "Revise: " + step["step_text"]))
    conn.commit()
    conn.close()


def make_plan(title, deadline, minutes, material):
    """Sarvam 105B: goal -> list of (date, step), spread from today to the deadline (max 30 steps)."""
    today = date.today()
    total_days = (deadline - today).days + 1
    n = max(1, min(total_days, 30))
    text = f"Goal: {title}\nDeadline: {deadline.isoformat()}\nMaterial:\n{material or 'none'}"
    data = ask_json(PLAN_PROMPT.format(days=n, minutes=minutes), text) or {}
    steps = []
    for s in data.get("steps") or []:
        if isinstance(s, dict):
            s = s.get("step") or s.get("text") or ""
        s = str(s).strip()
        if s:
            steps.append(s)
    steps = steps[:n]
    if not steps:
        return []
    gap = total_days / len(steps)
    return [((today + timedelta(days=int(i * gap))).isoformat(), s) for i, s in enumerate(steps)]


# ---------- Sarvam helpers ----------

# app and money words Saaras should spell our way (check-ins mix them into every language)
KEYTERMS = ["Swiggy", "Zomato", "Blinkit", "Zepto", "Uber", "Ola", "Rapido", "Netflix", "Amazon",
            "Flipkart", "PhonePe", "Paytm", "UPI", "auto", "gym", "rupees"]


def speech_to_text(path, lang=None):
    """Saaras: audio file -> (text, detected language).
    codemix mode keeps English words like Swiggy and auto in English letters;
    lang is the language the user picked (None = let Saaras detect it)."""
    options = {"model": "saaras:v4", "mode": "codemix", "keyterms": KEYTERMS}
    if lang in LANG_LABELS:
        options["language_code"] = lang
    with open(path, "rb") as f:
        result = client.speech_to_text.transcribe(file=f, **options)
    return result.transcript, result.language_code or lang


# words Dictate should spell our way in long check-ins
DICTATE_WORDS = [{"word": w} for w in ["Swiggy", "Zomato", "Blinkit", "Zepto", "Uber", "Ola", "Rapido",
                                          "Netflix", "Amazon", "Flipkart", "PhonePe", "Paytm", "UPI", "gym"]]


def long_speech_to_text(path, lang=None):
    """Dictate: check-ins longer than 30 seconds (up to 3 minutes) -> (text, detected language)"""
    with open(path, "rb") as f:
        job = client.dictate.jobs.create(file=("checkin.webm", f, "audio/webm"),
                                         language_code=lang if lang in LANG_LABELS else "auto",
                                         mode="codemix", style={"preset": "clean"}, vocabulary=DICTATE_WORDS)
    try:
        for _ in range(60):  # wait up to 2 minutes
            result = client.dictate.jobs.get(job.job_id)
            if result.job_state == "Completed":
                lang = result.result.language_code or "en-IN"
                return result.result.text, lang.replace("or-IN", "od-IN")  # Dictate calls Odia or-IN
            if result.job_state == "Failed":
                raise RuntimeError(result.error.code if result.error else "Dictate failed")
            time.sleep(2)
        raise RuntimeError("Dictate took too long")
    finally:
        try:
            client.dictate.jobs.delete(job.job_id)  # don't keep the recording on Sarvam's side
        except Exception:
            pass


# languages a cloned voice can speak (Content Studio)
CLONE_LANGS = ["as-IN", "bn-IN", "en-IN", "gu-IN", "hi-IN", "kn-IN", "ml-IN", "mr-IN", "od-IN", "pa-IN", "ta-IN", "te-IN"]


def save_my_voice(path, lang):
    """Content Studio (instant voice cloning): a 10-15 second clip -> a saved voice id"""
    old = get_setting("voice_id")
    with open(path, "rb") as f:
        result = client.voice_cloning.create_voice(file=("my_voice.webm", f, "audio/webm"),
                                                   name="daytally-me", language=lang)
    if old:
        try:
            client.voice_cloning.delete_voice(old)  # keep only one cloned voice
        except Exception:
            pass
    set_setting("voice_id", result.data.voice_id)
    return result.data.reference_text


def speak_in_my_voice(text, lang):
    """Content Studio: speaks the text in the user's cloned voice (mp3, base64)"""
    options = {"language_code": lang} if lang in CLONE_LANGS else {}
    response = client.voice_cloning.convert(voice_id=get_setting("voice_id"), text=text[:1000],
                                            output_audio_codec="mp3", **options)
    return response.audio


def ask_json(system_prompt, text, model="sarvam-105b"):
    """Sarvam 105B (or another Token Factory model): returns the JSON object in its reply. Tries twice if the JSON is broken."""
    for attempt in range(2):
        response = client.chat.completions_v2(
            model=model,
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


def grade_answer(question, correct, answer):
    """Sarvam Prism: is the spoken quiz answer correct, partly correct or wrong?"""
    response = client.decisions.create(
        model="sarvam-prism",
        state=f"Question: {question}\nCorrect answer: {correct}\nThe person's spoken answer: {answer}",
        questions={
            "grade": {
                "type": "choice",
                "instructions": "How correct is the person's answer?",
                "criteria": {
                    "correct": "Has the key idea of the correct answer, even in other words or another language",
                    "partly": "Has part of the key idea but misses something important",
                    "wrong": "Wrong, unrelated, or no real answer",
                },
            },
        },
    )
    result = response.answers["grade"]
    return result.choice, round(result.probabilities[result.choice] * 100)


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


# Token Factory: a small, fast open-weight model for simple sorting jobs
FAST_MODEL = "gemma4"


def categorize(descriptions):
    """Token Factory (Gemma 4): one category per transaction description. Falls back to Sarvam 105B."""
    lines = "\n".join(f"{i}: {d}" for i, d in enumerate(descriptions))
    try:
        data = ask_json(CATEGORY_PROMPT, lines, model=FAST_MODEL)
    except Exception as e:
        print("token factory error:", e)
        data = None
    if not data:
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
    goals = get_goals(conn)
    conn.close()
    return render_template("index.html", stats=stats, user=stats["user"], entries=entries, goals=goals)


@app.route("/checkin")
def checkin():
    return render_template("checkin.html", labels=LANG_LABELS, samples=SAMPLES)


@app.route("/api/checkin", methods=["POST"])
def api_checkin():
    # voice from the mic, or typed text (handy for testing)
    heard_by = None
    if "audio" in request.files:
        request.files["audio"].save("checkin.webm")
        seconds = float(request.form.get("seconds") or 0)
        spoken = request.form.get("lang")  # language picked on the page, or "auto"
        if seconds and seconds < 1.5:
            return jsonify({"error": "That was too short to hear. Tap, speak, then tap again to stop."}), 400
        try:
            if seconds > 28:
                transcript, lang = long_speech_to_text("checkin.webm", spoken)  # Dictate: long check-ins
                heard_by = "Dictate"
            else:
                transcript, lang = speech_to_text("checkin.webm", spoken)  # Saaras: up to 30 seconds
                heard_by = "Saaras"
        except Exception as e:
            print("speech error:", e)
            return jsonify({"error": "Sorry, I couldn't hear that clearly. Please try again."}), 500
    else:
        transcript = request.form.get("text", "")
        lang = request.form.get("lang", "en-IN")
    lang = lang or "en-IN"

    if not transcript or not transcript.strip():
        return jsonify({"error": "I couldn't hear anything. Please try again."}), 400

    # tell 105B which goal steps are planned for today, so it can mark them done
    conn = get_db()
    for g in conn.execute("SELECT * FROM goals WHERE user_id=1").fetchall():
        update_goal(conn, g)
    steps = todays_steps(conn)
    conn.close()
    prompt_text = transcript
    if steps:
        prompt_text += "\n\nToday's goal steps (id: step):\n" + "\n".join(f"{s['id']}: {s['step_text']}" for s in steps)

    data = ask_json(SYSTEM_PROMPT, prompt_text)
    if data is None:
        return jsonify({"error": "Sorry, I couldn't understand that. Please try again."}), 500

    save_records(data)
    save_goal_progress(data, [s["id"] for s in steps])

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

    return jsonify({"transcript": transcript, "language": lang, "records": data, "heard_by": heard_by,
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

    has_voice = get_setting("voice_id") is not None
    my_voice = request.args.get("voice") == "me" and has_voice
    audio, mime = None, "audio/wav"
    if my_voice:
        try:
            audio, mime = speak_in_my_voice(text, lang), "audio/mpeg"
        except Exception as e:
            print("voice cloning error:", e)
            my_voice = False
    if audio is None:
        audio = text_to_speech(text, lang)  # Bulbul
    return render_template("brief.html", facts=facts, text=text, audio=audio, mime=mime,
                           lang=lang, languages=LANG_NAMES, labels=LANG_LABELS,
                           has_voice=has_voice, my_voice=my_voice)


@app.route("/api/my-voice", methods=["POST"])
def api_my_voice():
    if request.form.get("consent") != "yes":
        return jsonify({"error": "Please confirm that this is your own voice."}), 400
    if "audio" not in request.files:
        return jsonify({"error": "No recording received."}), 400
    request.files["audio"].save("my_voice.webm")
    lang = request.form.get("lang", "en-IN")
    try:
        heard = save_my_voice("my_voice.webm", lang if lang in CLONE_LANGS else "en-IN")
    except Exception as e:
        print("voice cloning error:", e)
        return jsonify({"error": "That clip didn't work. Record 10-15 seconds in a quiet room and try again."}), 400
    return jsonify({"ok": True, "heard": heard})


@app.route("/api/my-voice/delete", methods=["POST"])
def api_my_voice_delete():
    voice_id = get_setting("voice_id")
    if voice_id:
        try:
            client.voice_cloning.delete_voice(voice_id)
        except Exception as e:
            print("voice delete error:", e)
        set_setting("voice_id", None)
    return redirect("/brief")


@app.route("/statement", methods=["GET", "POST"])
def statement():
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=1").fetchone()
    conn.close()
    lang = request.form.get("lang", user["language"])
    page = {"languages": LANG_NAMES, "labels": LANG_LABELS, "lang": lang, "result": None, "error": None}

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


@app.route("/goals", methods=["GET", "POST"])
def goals():
    error = None
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        minutes = request.form.get("minutes", "30")
        material = request.form.get("material", "").strip()
        try:
            deadline = date.fromisoformat(request.form.get("deadline", ""))
        except ValueError:
            deadline = None
        if not title or not deadline or deadline < date.today():
            error = "Please enter a goal and a deadline from today onwards."
        else:
            plan = make_plan(title, deadline, minutes, material)
            if not plan:
                error = "Sorry, I couldn't make a plan. Please try again."
            else:
                conn = get_db()
                cur = conn.execute("INSERT INTO goals(user_id, title, deadline, material_text) VALUES(1, ?, ?, ?)",
                                   (title, deadline.isoformat(), material))
                for day, step in plan:
                    conn.execute("INSERT INTO goal_steps(goal_id, day, step_text) VALUES(?, ?, ?)",
                                 (cur.lastrowid, day, step))
                conn.commit()
                conn.close()
                return redirect("/goals")

    conn = get_db()
    goal_list = get_goals(conn)
    conn.close()
    return render_template("goals.html", goals=goal_list, error=error, today=date.today().isoformat())


@app.route("/goals/step/<int:step_id>/done", methods=["POST"])
def step_done(step_id):
    conn = get_db()
    conn.execute("UPDATE goal_steps SET done=1 WHERE id=?", (step_id,))
    conn.commit()
    conn.close()
    return redirect(request.referrer or "/goals")


@app.route("/goals/<int:goal_id>/delete", methods=["POST"])
def delete_goal(goal_id):
    conn = get_db()
    conn.execute("DELETE FROM goal_steps WHERE goal_id=?", (goal_id,))
    conn.execute("DELETE FROM goals WHERE id=? AND user_id=1", (goal_id,))
    conn.commit()
    conn.close()
    return redirect("/goals")


@app.route("/quiz")
def quiz():
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=1").fetchone()
    # quiz on the last step you finished; if none yet, on today's step
    step = conn.execute("""SELECT goal_steps.*, goals.title, goals.material_text FROM goal_steps
                           JOIN goals ON goals.id = goal_steps.goal_id
                           WHERE goals.user_id=1 AND goal_steps.done=1
                           ORDER BY goal_steps.day DESC, goal_steps.id DESC LIMIT 1""").fetchone()
    if step is None:
        step = conn.execute("""SELECT goal_steps.*, goals.title, goals.material_text FROM goal_steps
                               JOIN goals ON goals.id = goal_steps.goal_id
                               WHERE goals.user_id=1 AND goal_steps.day=? LIMIT 1""",
                            (date.today().isoformat(),)).fetchone()
    conn.close()

    lang = request.args.get("lang", user["language"])
    page = {"step": step, "questions": [], "questions_json": [], "lang": lang, "languages": LANG_NAMES,
            "labels": LANG_LABELS}
    if step is None:
        return render_template("quiz.html", **page)

    text = f"Goal: {step['title']}\nStudy step: {step['step_text']}\nMaterial:\n{step['material_text'] or 'none'}"
    data = ask_json(QUIZ_PROMPT.format(language=LANG_NAMES.get(lang, "English")), text) or {}
    questions = [q for q in data.get("questions", []) if isinstance(q, dict) and q.get("q")][:3]
    for q in questions:
        q["audio"] = text_to_speech(q["q"], lang)
    page["questions"] = questions
    page["questions_json"] = [{"q": q["q"], "a": q.get("a", "")} for q in questions]
    return render_template("quiz.html", **page)


@app.route("/api/quiz/answer", methods=["POST"])
def api_quiz_answer():
    question = request.form.get("q", "")
    correct = request.form.get("a", "")
    lang = request.form.get("lang", "en-IN")
    if "audio" in request.files:
        request.files["audio"].save("answer.webm")
        answer, _ = speech_to_text("answer.webm", lang)
    else:
        answer = request.form.get("text", "")
    if not answer or not answer.strip():
        return jsonify({"error": "I couldn't hear an answer. Please try again."}), 400

    try:
        grade, confidence = grade_answer(question, correct, answer)
    except Exception as e:
        print("Prism error:", e)
        return jsonify({"error": "Sorry, I couldn't check that answer. Please try again."}), 500

    prefix = {"correct": "Correct, well done!",
              "partly": "Almost. The full answer is:",
              "wrong": "Not quite. The answer is:"}.get(grade, "The answer is:")
    feedback = translate(prefix, lang)
    if grade != "correct":
        feedback += " " + correct
    return jsonify({"answer": answer, "grade": grade, "confidence": confidence,
                    "feedback": feedback, "audio": text_to_speech(feedback, lang)})


@app.route("/talk")
def talk():
    return render_template("talk.html", org=AGENT_ORG, workspace=AGENT_WORKSPACE, app_id=AGENT_APP,
                           ready=bool(os.getenv("SARVAM_AGENTS_KEY")))


# the voice widget asks this route for a short-lived call link;
# the Voice Agents key stays on the server and never reaches the browser
@app.route("/api/sarvam/<path:sub>")
def voice_agent_link(sub):
    if sub != AGENT_URL_PATH:
        return jsonify({"error": "Not allowed"}), 403
    key = os.getenv("SARVAM_AGENTS_KEY")
    if not key:
        return jsonify({"error": "Voice agent is not set up yet"}), 503

    # at most 10 calls per hour from one visitor
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0]
    now = time.time()
    recent = [t for t in agent_calls.get(ip, []) if now - t < 3600]
    if len(recent) >= 10:
        return jsonify({"error": "Too many calls, please try again later"}), 429
    agent_calls[ip] = recent + [now]

    try:
        r = httpx.get("https://apps.sarvam.ai/api/app-runtime/" + sub, params=request.args,
                      headers={"X-API-Key": key}, timeout=20)
    except Exception as e:
        print("Voice agent error:", e)
        return jsonify({"error": "Could not reach the voice agent"}), 502
    return r.content, r.status_code, {"Content-Type": r.headers.get("content-type", "application/json")}


# runs on start-up, both locally and on Render (gunicorn doesn't run the __main__ block)
create_tables()
seed_demo()
seed_demo_goal()

if __name__ == "__main__":
    app.run(debug=True)