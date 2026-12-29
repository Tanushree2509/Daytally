# Daytally

**A once-a-day voice assistant that tracks your money, habits and goals, in your own language.**

Built for the Sarvam Year-End Hackathon (Dec 25–30, 2026) · Track: Open Initiative

🔗 **Live demo:** https://daytally.onrender.com
*(Free hosting: the first visit can take about 50 seconds to wake up. Sample data is preloaded.)*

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
| [Import statement](https://daytally.onrender.com/statement) | Upload a statement PDF, or use the [sample statement](https://daytally.onrender.com/static/sample_statement.pdf) (fake data) |

## Features
- 🎙 **Voice check-in** in 10 Indian languages, English, or a mix like Hinglish
- 🧾 **Automatic logging** of spends, habits, study/work hours and tomorrow's task
- ⚠️ **Impulse-spend check** with a calibrated probability, spoken in your language
- 📊 **Dashboard:** spend by category, food-delivery limit meter, habit streaks
- ☀️ **Spoken morning brief** in your language, in a Bulbul voice or **in your own cloned voice**
- 📄 **Statement import:** reads every transaction from a PDF, fills in forgotten spends, and replaces spoken numbers with real ones so nothing is counted twice
- 💡 **One concrete saving tip** after each import, spoken aloud
- 🎯 Goal coach with a daily plan and spoken quiz *(in progress)*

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
| Understand it | **Sarvam 105B** (LLM) | Pulls out spends, habits, hours and tasks as JSON; categorises transactions; writes the brief and saving tip |
| Judge a spend | **Sarvam Prism** (decisions) | Answers "Is this an impulse spend?" with a probability, so warnings are calibrated, not guessed |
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
```

## Tech stack
Python · Flask · SQLite · HTML/CSS/JavaScript · Chart.js · Render

## Project structure
```
daytally/
├── app.py                    # Flask app, database, Sarvam calls
├── test_sarvam.py            # quick test of Bulbul, Saaras and Sarvam 105B
├── requirements.txt
├── static/
│   └── sample_statement.pdf  # fake statement for trying the import
└── templates/
    ├── index.html            # dashboard
    ├── checkin.html          # voice check-in
    ├── brief.html            # morning brief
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
Create a `.env` file:
```
SARVAM_API_KEY=your_key_here
SARVAM_AGENTS_KEY=your_voice_agents_key
```
Then:
```
python app.py           # open http://127.0.0.1:5000
```
On first run, the app fills the database with 14 days of sample data so the dashboard isn't empty.

**Deploy (Render):** Build command `pip install -r requirements.txt`, start command `gunicorn app:app --timeout 180`, environment variables `SARVAM_API_KEY` and `SARVAM_AGENTS_KEY` (the Voice Agents key, from the Voice Agents dashboard).


---
*The sample statement in this repo is fake data made for the demo.*