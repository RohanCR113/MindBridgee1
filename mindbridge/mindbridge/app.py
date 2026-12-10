import os, sqlite3, uuid, json, datetime as dt
from collections import defaultdict
import requests
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify, session
from rag import retrieve, KB
from safety import assess_risk, LABEL, HELPLINES, CRISIS_REPLY

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret")
DB = os.path.join(os.path.dirname(__file__), "mindbridge.db")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

SYSTEM = """You are MindBridge, a warm, non-judgmental mental health awareness companion.
Rules: listen actively, reflect the person's feelings first, then offer at most 1-2 small practical coping ideas drawn from the CONTEXT when relevant.
Keep replies under 120 words, plain language, no diagnoses, no medication advice, no lecturing. Ask one gentle open question at the end.
You are NOT a substitute for professional care; mention professional help gently when distress is persistent. Never give methods of self-harm.
If the user seems at risk, encourage contacting helplines (India Tele-MANAS 14416, emergency 112) and trusted people."""

def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, contact_name TEXT, contact_info TEXT, consent INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS checkins(id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT, ts TEXT, mood INTEGER, stress INTEGER, note TEXT, risk INTEGER);
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT, ts TEXT, role TEXT, content TEXT, risk INTEGER);
        CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT, ts TEXT, reason TEXT, sent_to TEXT);
        """)
init_db()

def uid():
    if "uid" not in session:
        session["uid"] = uuid.uuid4().hex
        with db() as c: c.execute("INSERT OR IGNORE INTO users(id) VALUES(?)", (session["uid"],))
    return session["uid"]

now = lambda: dt.datetime.now().isoformat(timespec="seconds")

def llm(messages, temperature=0.6, max_tokens=350):
    key = os.getenv("GROQ_API_KEY")
    if not key: return None
    try:
        r = requests.post(GROQ_URL, headers={"Authorization": f"Bearer {key}"}, timeout=30,
                          json={"model": MODEL, "messages": messages, "temperature": temperature, "max_tokens": max_tokens})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        app.logger.warning("Groq error: %s", e); return None

def maybe_alert(u, level, reason):
    """Consent-based alert: only fires if the user opted in and added a trusted contact. Logged here; plug in SMS/email in send step."""
    with db() as c:
        row = c.execute("SELECT * FROM users WHERE id=?", (u,)).fetchone()
        if level >= 3 and row and row["consent"] and row["contact_info"]:
            c.execute("INSERT INTO alerts(uid,ts,reason,sent_to) VALUES(?,?,?,?)", (u, now(), reason, f'{row["contact_name"]} ({row["contact_info"]})'))
            return {"sent": True, "to": row["contact_name"] or row["contact_info"]}
    return {"sent": False}

def fallback_reply(ctx):
    tip = f"\n\nSomething that may help - **{ctx[0]['title']}**: {ctx[0]['text']}" if ctx else ""
    return "Thank you for sharing that with me. What you're feeling is valid, and you're not alone." + tip + "\n\nWould you like to tell me more about what's been weighing on you?"

@app.route("/")
def index():
    uid(); return render_template("index.html", helplines=HELPLINES, kb=KB)

@app.post("/api/chat")
def chat():
    u = uid(); text = (request.json.get("message") or "").strip()[:1500]
    if not text: return jsonify(error="empty"), 400
    level, signals = assess_risk(text)
    with db() as c:
        c.execute("INSERT INTO messages(uid,ts,role,content,risk) VALUES(?,?,?,?,?)", (u, now(), "user", text, level))
        hist = [dict(r) for r in c.execute("SELECT role,content FROM messages WHERE uid=? ORDER BY id DESC LIMIT 7", (u,))][::-1][:-1]
    alert = maybe_alert(u, level, "High-risk language in chat") if level >= 3 else {"sent": False}
    ctx = retrieve(text)
    if level >= 3:
        reply = CRISIS_REPLY
    else:
        ctx_txt = "\n".join(f"- {d['title']}: {d['text']}" for d in ctx) or "(none)"
        msgs = [{"role": "system", "content": SYSTEM + f"\n\nCONTEXT (retrieved):\n{ctx_txt}\nDetected distress level: {LABEL[level]}."}] + hist + [{"role": "user", "content": text}]
        reply = llm(msgs) or fallback_reply(ctx)
    with db() as c: c.execute("INSERT INTO messages(uid,ts,role,content,risk) VALUES(?,?,?,?,?)", (u, now(), "assistant", reply, level))
    return jsonify(reply=reply, risk=LABEL[level], level=level, signals=signals, sources=[d["title"] for d in ctx], alert=alert, show_help=level >= 2)

@app.post("/api/checkin")
def checkin():
    u = uid(); d = request.json
    mood, stress, note = int(d.get("mood", 3)), int(d.get("stress", 5)), (d.get("note") or "").strip()[:3000]
    level, signals = assess_risk(note) if note else (0, [])
    if mood <= 1 and stress >= 9: level = max(level, 2)
    with db() as c: c.execute("INSERT INTO checkins(uid,ts,mood,stress,note,risk) VALUES(?,?,?,?,?,?)", (u, now(), mood, stress, note, level))
    alert = maybe_alert(u, level, "High-risk language in journal") if level >= 3 else {"sent": False}
    ctx = retrieve(note or f"stress {stress}", k=2)
    reflection = None
    if level < 3 and note:
        reflection = llm([{"role": "system", "content": SYSTEM + "\nGive a brief (max 70 words) empathetic reflection on this journal entry and one small suggestion.\nCONTEXT:\n" + "\n".join(f"- {x['title']}: {x['text']}" for x in ctx)},
                          {"role": "user", "content": note}], max_tokens=200)
    if level >= 3: reflection = CRISIS_REPLY
    reflection = reflection or ("Thanks for checking in. Noticing how you feel is a strong first step." + (f" Try: {ctx[0]['title']} - {ctx[0]['text']}" if ctx else ""))
    return jsonify(risk=LABEL[level], level=level, signals=signals, reflection=reflection, alert=alert, show_help=level >= 2)

def forecast(days):
    """Daily stress series -> exponential smoothing + linear trend; flags predicted peaks."""
    vals = [days[k] for k in sorted(days)]
    if len(vals) < 3: return None
    n = len(vals); xs = range(n); mx, my = (n - 1) / 2, sum(vals) / n
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, vals)) / (sum((x - mx) ** 2 for x in xs) or 1)
    s = vals[0]
    for v in vals[1:]: s = 0.5 * v + 0.5 * s
    pred = [round(max(0, min(10, s + slope * (i + 1))), 1) for i in range(3)]
    return {"pred": pred, "slope": round(slope, 2), "peak": max(pred) >= 7 or slope > 0.6}

TIPS = {"high": ["Plan a rest day and reduce non-essential commitments.", "Schedule 2 breathing breaks (box breathing) daily.", "Talk to a trusted person or counsellor this week.", "Protect sleep: fixed bedtime, no screens 1 hour before."],
        "ok": ["Keep your routine: sleep, meals, movement.", "Journal briefly each evening.", "Plan one enjoyable activity this week."]}

@app.get("/api/insights")
def insights():
    u = uid()
    with db() as c:
        rows = [dict(r) for r in c.execute("SELECT * FROM checkins WHERE uid=? ORDER BY ts", (u,))]
        alerts = [dict(r) for r in c.execute("SELECT ts,reason,sent_to FROM alerts WHERE uid=? ORDER BY id DESC LIMIT 5", (u,))]
    days = defaultdict(list); moods = defaultdict(list)
    for r in rows:
        k = r["ts"][:10]; days[k].append(min(10, r["stress"] + r["risk"] * 1.5)); moods[k].append(r["mood"])
    dstress = {k: sum(v) / len(v) for k, v in days.items()}
    fc = forecast(dstress)
    labels = sorted(dstress)[-14:]
    return jsonify(labels=labels, stress=[round(dstress[k], 1) for k in labels], mood=[round(sum(moods[k]) / len(moods[k]), 1) for k in labels],
                   forecast=fc, tips=TIPS["high" if fc and fc["peak"] else "ok"], alerts=alerts, total=len(rows))

@app.post("/api/consent")
def consent():
    u = uid(); d = request.json
    with db() as c: c.execute("UPDATE users SET consent=?, contact_name=?, contact_info=? WHERE id=?",
                              (1 if d.get("consent") else 0, (d.get("name") or "")[:80], (d.get("contact") or "")[:120], u))
    return jsonify(ok=True)

@app.post("/api/reset")
def reset():
    u = uid()
    with db() as c:
        for t in ("checkins", "messages", "alerts"): c.execute(f"DELETE FROM {t} WHERE uid=?", (u,))
    return jsonify(ok=True)

if __name__ == "__main__":
    app.run(debug=True, port=5000)
