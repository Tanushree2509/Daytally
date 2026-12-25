import sqlite3
from flask import Flask, render_template

app = Flask(__name__)
DB = "daytally.db"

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

@app.route("/")
def home():
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=1").fetchone()
    conn.close()
    return render_template("index.html", user=user)

if __name__ == "__main__":
    create_tables()
    app.run(debug=True)