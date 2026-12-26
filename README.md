# Daytally

**A once-a-day voice assistant that tracks your money, habits and goals, in your own language.**

Built for the Sarvam Year-End Hackathon (Dec 25–30, 2026) · Track: Open Initiative

🔗 **Live demo:** <add Render link>

---

## The idea
At night you speak for 30 seconds in Hindi, Kannada, English or a mix about how your day went. Daytally turns it into records (spends, habits, study hours, tomorrow's task). In the morning it tells you, out loud, how you're doing and what to do first.

**Core loop**
1. **Evening check-in:** speak for 30 seconds in any language.
2. **Daytally logs it:** spends, habits, hours and tomorrow's top task become structured records.
3. **Morning brief:** a short spoken summary covering yesterday's numbers, streaks, spending against your limit, and one thing to do first.

**Example**
> "Aaj Swiggy pe 340 gaye, auto 60, gym nahi gayi, do ghante padhai ki. Kal subah 7 baje gym jaana hai."

Daytally logs: food delivery ₹340, travel ₹60, gym missed, study 2 h, tomorrow: gym at 7 AM. It also warns that the ₹340 order looks like an impulse spend.


## Features
- 🎙 **Voice check-in** in Hindi, Kannada, English, Tamil or a mix
- 🧾 **Automatic logging** of spends, habits, study/work hours and tomorrow's task
- ⚠️ **Impulse-spend check** with a calibrated probability, not a guess
- 📊 **Dashboard:** spend by category, food-delivery limit meter, habit streaks
- ☀️ **Spoken morning brief** in your language
- 📄 Statement PDF import *(in progress)*
- 🎯 Goal coach with a daily plan and spoken quiz *(in progress)*

## Built on Sarvam
| Step | Sarvam product | What it does in Daytally |
|---|---|---|
| Hear the check-in | **Saaras** (speech-to-text) | Turns a voice note in any Indian language, or a mix, into text |
| Understand it | **Sarvam 105B** (LLM) | Pulls out spends, habits, hours and tasks as JSON; writes the morning brief |
| Judge a spend | **Sarvam Prism** (decisions) | Answers "Is this an impulse spend?" with a probability |
| Speak the brief | **Bulbul** (text-to-speech) | Reads replies and the morning brief aloud |
| Read a statement | **Document AI** | Extracts transactions from a UPI/bank statement PDF *(in progress)* |
| Switch languages | **Mayura / Sarvam Translate** | Speak and listen in one language, store records in another *(in progress)* |

**Design choice:** Python calculates all the numbers (totals, streaks, money left). The LLM only puts them into words, so the morning brief never gets a number wrong.

## How it works
```
Mic (browser) → Saaras → Sarvam 105B → JSON → SQLite
                                         ↓
                              Sarvam Prism (impulse check)
                                         ↓
                              Bulbul → spoken reply

Morning: SQLite → Python stats → Sarvam 105B (writes brief) → Bulbul → audio
```

## Tech stack
Python · Flask · SQLite · HTML/CSS/JavaScript · Chart.js 



## How to run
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
```
Then:
```
python test_sarvam.py   # tests Bulbul, Saaras and Sarvam 105B
python app.py           # open http://127.0.0.1:5000
```
On first run, the app fills the database with 14 days of sample data so the dashboard isn't empty.

