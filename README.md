# Daytally

**A once-a-day voice assistant that tracks your money, habits and goals, in your own language.**

Built for the Sarvam Year-End Hackathon (Dec 25–30, 2026) · Track: Open Initiative

🔗 **Live demo:** https://daytally.onrender.com
*(Free hosting: the first visit can take about 50 seconds to wake up. Sample data is preloaded. No login needed.)*

📦 **Code:** https://github.com/Tanushree2509/Daytally (public)

**At a glance**
- **What it does:** you talk about your day; Daytally logs your spends, habits and study hours, and speaks a morning brief back to you in your language. [Details](#the-idea)
- **How to run it:** [How to run locally](#how-to-run-locally)
- **Sarvam products used (10):** Saaras, Sarvam Dictate, Sarvam 105B, Sarvam Prism, Mayura, Bulbul, Document AI, Token Factory, Content Studio, Voice Agents. [What each one does](#built-on-sarvam)
- **No keys in the code:** all API keys are read from environment variables. [Security](#security)

---

## The idea
At night you speak for 30 seconds in any of **10 Indian languages**, English, or a mix about how your day went. Daytally turns it into records (spends, habits, study hours, tomorrow's task). In the morning it tells you, out loud, how you're doing and what to do first.

**Core loop**
1. **Evening check-in:** speak for 30 seconds (or up to 3 minutes) in any language.
2. **Daytally logs it:** spends, habits, hours and tomorrow's top task become structured records.
3. **Morning brief:** a short spoken summary covering yesterday's numbers, streaks, spending against your limit, and one thing to do first.

**Example**
> "Aaj raat 11 baje Swiggy pe 340 gaye, auto 60, gym nahi gayi, do ghante padhai ki. Kal subah 7 baje gym jaana hai."

Daytally logs: food delivery ₹340, travel ₹60, gym missed, study 2 h, tomorrow: gym at 7 AM. It also warns, in your language, that the late-night order looks like an impulse spend.

## The problem
- Expense and habit apps need typing and tapping every day, and most people stop within two weeks.
- Small spends (a ₹120 food order, an ₹80 snack) feel invisible but add up to thousands a month.
- Almost every tracker is English and text-only, while many people think and talk about money in their own language.
- Information is scattered across UPI apps, bank statements and memory.

## Try it
| Page | What to do |
|---|---|
| [Dashboard](https://daytally.onrender.com) | Spend by category, food-delivery limit meter, habit streaks |
| [Evening check-in](https://daytally.onrender.com/checkin) | Press the mic and talk about your day, or click **Send** to try the example |
| [Morning brief](https://daytally.onrender.com/brief) | Hear your brief; switch between 10 Indian languages and English |
| [Goals](https://daytally.onrender.com/goals) | Add a goal and a deadline; Daytally makes a day-by-day plan you can tick off |
| [Quiz](https://daytally.onrender.com/quiz) | Three spoken questions on your last study step; answer out loud and get it graded |
| [Talk](https://daytally.onrender.com/talk) | Call Daytally Buddy, a live voice agent (allow the microphone; works best in Chrome) |
| [Import statement](https://daytally.onrender.com/statement) | Upload a statement PDF, or use the [sample statement](https://daytally.onrender.com/static/sample_statement.pdf) (fake data) |

## Features
- 🎙 **Voice check-in** in 10 Indian languages, English, or a mix like Hinglish
- 🧾 **Automatic logging** of spends, habits, study/work hours and tomorrow's task
- ⚠️ **Impulse-spend check** with a calibrated probability, spoken in your language
- 📊 **Dashboard:** spend by category, food-delivery limit meter, habit streaks
- ☀️ **Spoken morning brief** in your language, in a Bulbul voice or **in your own cloned voice**
- 📄 **Statement import:** reads every transaction from a PDF, fills in forgotten spends, and replaces spoken numbers with real ones so nothing is counted twice
- 💡 **One concrete saving tip** after each import, spoken aloud
- 🎯 **Goal coach:** a day-by-day study plan for any goal and deadline, with steps you tick off
- 🧠 **Spoken quiz:** three questions on what you studied; answer by voice and Sarvam Prism grades it
- 🗣 **Talk to Daytally Buddy:** a live voice conversation for tips and a quick reflection on your day

## Languages
Every part of Daytally works in **10 Indian languages + English**: the check-in (Saaras), the spoken replies, warnings and tips (Mayura + Bulbul), the morning brief and the quiz.

| | | | | |
|---|---|---|---|---|
| हिन्दी Hindi | বাংলা Bengali | ગુજરાતી Gujarati | ಕನ್ನಡ Kannada | മലയാളം Malayalam |
| मराठी Marathi | ଓଡ଼ିଆ Odia | ਪੰਜਾਬੀ Punjabi | தமிழ் Tamil | తెలుగు Telugu |

On the check-in page, pick a language and click **Send** to try its example sentence, or just speak: Saaras detects the language by itself.

## Built on Sarvam
Sarvam is the whole pipeline, not one API call: speech in, understanding, decisions, documents and speech out.

| Step | Sarvam product | What it does in Daytally |
|---|---|---|
| Hear the check-in | **Saaras** (speech-to-text) | Turns a voice note in any Indian language, or a mix, into text |
| Hear long check-ins | **Sarvam Dictate** | Check-ins longer than 30 seconds (up to 3 minutes) go to a Dictate job, which returns clean text with brand names like Swiggy spelled right |
| Understand it | **Sarvam 105B** (LLM) | Pulls out spends, habits, hours and tasks as JSON; writes the brief, saving tip, goal plans and quiz questions |
| Judge a spend | **Sarvam Prism** (decisions) | Answers "Is this an impulse spend?" with a probability, so warnings are calibrated, not guessed; also grades spoken quiz answers |
| Read a statement | **Document AI** | Extracts every transaction from a bank/UPI statement PDF |
| Switch languages | **Mayura / Sarvam Translate** | Translates warnings and tips into the user's language |
| Speak | **Bulbul** (text-to-speech) | Reads replies, warnings, tips and the morning brief aloud |
| Sort statement spends | **Token Factory** (Gemma 4, open-weight) | Each bank-statement line is sorted into a category (food delivery, rent, subscriptions...) by a fast, cheap open model; Sarvam 105B is the fallback |
| Speak in your own voice | **Content Studio** (instant voice cloning) | Record 12 seconds once (with consent); the morning brief is then read in your own voice, in any of the 10 languages. One tap deletes the voice. |
| Talk to Daytally Buddy | **Voice Agents** (Samvaad) | A live voice agent you can talk to in the browser: it explains Daytally, gives budgeting, study and habit tips, and runs a quick 3-question reflection on your day, in English, Hindi, Kannada, Tamil or Telugu. The Voice Agents key stays on the server: the page only gets a short-lived call link. |

**Design choices**
- **Python does the maths, the LLM does the words.** Totals, streaks and money left are calculated in code, so the brief never gets a number wrong.
- **Honest numbers.** Spoken spends are provisional. A statement import replaces them with the real figures for the same dates, so nothing is counted twice.

## How it works
```
Evening:   Mic → Saaras (≤30 s) or Dictate (longer) → Sarvam 105B → JSON → SQLite
                                       ↓
                            Sarvam Prism (impulse?) → Mayura → Bulbul → spoken reply

Morning:   SQLite → Python stats → Sarvam 105B (writes brief) → Bulbul → audio

Statement: PDF → Document AI → transactions → Sarvam 105B (categories) → SQLite
                                            → saving tip → Mayura → Bulbul

Goals:     Goal + deadline → Sarvam 105B (daily plan) → quiz questions → Bulbul
           Spoken answer → Saaras → Sarvam Prism (grade) → Mayura → Bulbul

Talk:      Browser mic ⇄ Voice Agents (Daytally Buddy), through a short-lived link from the server
```

## Tech stack
Python · Flask · SQLite · HTML/CSS/JavaScript · Chart.js · Render

## Project structure
```
daytally/
├── app.py                    # Flask app, database, Sarvam calls
├── test_sarvam.py            # quick test of Bulbul, Saaras and Sarvam 105B
├── requirements.txt
├── .gitignore                # keeps .env, the database and recordings out of git
├── static/
│   ├── style.css
│   └── sample_statement.pdf  # fake statement for trying the import
└── templates/
    ├── _head.html, _nav.html # shared header and top bar
    ├── index.html            # dashboard
    ├── checkin.html          # voice check-in
    ├── brief.html            # morning brief
    ├── goals.html            # goal plans
    ├── quiz.html             # spoken quiz
    ├── talk.html             # Daytally Buddy voice agent
    └── statement.html        # statement import
```

## How to run locally
```
git clone https://github.com/Tanushree2509/Daytally.git
cd Daytally
python -m venv venv
venv\Scripts\activate          # on Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
```
Get your own keys from the [Sarvam dashboard](https://indus.sarvam.ai/key-management), then create a file named `.env` in the project folder (it is already in `.gitignore`, so it never gets committed):
```
SARVAM_API_KEY=your_sarvam_api_key
SARVAM_AGENTS_KEY=your_voice_agents_key    # optional: only the Talk page needs it
```
Then:
```
python app.py           # open http://127.0.0.1:5000
```
Requirements: Python 3.11 (tested) and a microphone for the voice pages. Use Chrome or Edge for recording.
On first run, the app fills the database with 14 days of sample data so the dashboard isn't empty.

**Deploy (Render):** Build command `pip install -r requirements.txt`, start command `gunicorn app:app --timeout 180`, environment variables `SARVAM_API_KEY` and `SARVAM_AGENTS_KEY` (the Voice Agents key, from the Voice Agents dashboard).

## Security
- **No API keys or passwords are in the code or the git history.** `app.py` reads them from environment variables (`SARVAM_API_KEY`, `SARVAM_AGENTS_KEY`), loaded from a local `.env` file or set on the host.
- `.gitignore` excludes `.env`, the SQLite database, voice recordings and uploaded statements.
- The Voice Agents key never reaches the browser. The Talk page asks the server for a short-lived call link; the server only forwards that one request and limits it to 10 calls an hour per visitor.
- Voice cloning only uses a voice the user records themselves, after a consent tick, and one tap deletes it.

---
*The sample statement in this repo is fake data made for the demo.*