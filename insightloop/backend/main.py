"""InsightLoop backend - FastAPI + SQLite.
Run:  uvicorn main:app --reload
Docs: http://127.0.0.1:8000/docs
"""
import csv
import io
import random
import re
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from auth import AuthMiddleware, init_auth, router as auth_router

DB_PATH = Path(__file__).parent / "insightloop.db"

app = FastAPI(title="InsightLoop API")
# order matters: the middleware added LAST is the outermost, so CORS must come after auth
app.add_middleware(AuthMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)

# ---------------------------------------------------------------- classifier
POSITIVE = ["great", "love", "excellent", "good", "amazing", "awesome", "fast", "smooth",
            "happy", "perfect", "nice", "best", "easy", "helpful", "thank", "satisfied", "fantastic"]
NEGATIVE = ["not working", "not good", "delay", "slow", "bad", "worst", "poor", "broken", "failed",
            "fail", "disappointed", "rude", "late", "issue", "problem", "error", "crash", "refund",
            "damaged", "stuck", "unable", "cannot", "can't", "wrong", "angry", "terrible", "again"]
CATEGORIES = {
    "Payment Issues": ["payment", "pay ", "card", "refund", "checkout", "transaction", "upi", "charged", "billing"],
    "Delivery Delays": ["delivery", "delayed", "shipping", "courier", "arrived", "late", "package", "tracking"],
    "Product Quality": ["quality", "broken", "damaged", "defect", "cheap", "product", "feature", "size", "material"],
    "Website Speed": ["slow", "lag", "loading", "speed", "crash", "freeze", "app is", "website is"],
    "Customer Service": ["support", "service", "agent", "rude", "helpline", "response", "staff", "call"],
}
ADVICE = {
    "Payment Issues": "improving the payment process and adding more error messages",
    "Delivery Delays": "working with faster courier partners and sharing live tracking",
    "Product Quality": "adding stricter quality checks before dispatch",
    "Website Speed": "optimising page load time and fixing app slowdowns",
    "Customer Service": "reducing support response time and training the support team",
    "Other": "reviewing the latest feedback to find common themes",
}


def classify(text: str):
    t = " " + text.lower() + " "
    pos = sum(w in t for w in POSITIVE)
    neg = sum(w in t for w in NEGATIVE)
    if neg > pos:
        sentiment = "Negative"
    elif pos > neg:
        sentiment = "Positive"
    else:
        sentiment = "Neutral"

    if sentiment == "Negative":
        emotion = "Angry" if any(w in t for w in ["worst", "angry", "terrible", "again"]) else "Frustrated"
    elif sentiment == "Positive":
        emotion = "Delighted" if any(w in t for w in ["love", "amazing", "excellent", "fantastic"]) else "Happy"
    else:
        emotion = "Neutral"

    category, best = "Other", 0
    for name, words in CATEGORIES.items():
        hits = sum(w in t for w in words)
        if hits > best:
            category, best = name, hits
    return sentiment, emotion, category


# ------------------------------------------------------------------ database
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    conn.execute(
        """CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer TEXT NOT NULL,
            product TEXT NOT NULL,
            text TEXT NOT NULL,
            sentiment TEXT NOT NULL,
            emotion TEXT NOT NULL,
            category TEXT NOT NULL,
            created_at TEXT NOT NULL,
            review_status TEXT NOT NULL DEFAULT 'Pending',
            reviewed_sentiment TEXT,
            reviewed_emotion TEXT
        )"""
    )
    count = conn.execute("SELECT COUNT(*) FROM feedback").fetchone()[0]
    if count == 0:
        seed(conn)
    conn.commit()
    conn.close()


def seed(conn):
    rnd = random.Random(7)
    names = ["Rahul Sharma", "Sneha Patel", "Arjun Mehta", "Divya Reddy", "Karthik Nair", "Meena Iyer",
             "Vikram Singh", "Anita Das", "Rohit Verma", "Pooja Kapoor", "Suresh Kumar", "Lakshmi Rao"]
    products = ["Mobile App", "Website", "Product"]
    texts = (
        ["Payment is not working on checkout", "Payment failed but money was charged", "Card payment error again",
         "Refund still not received", "UPI transaction failed twice", "Checkout keeps showing an error"] * 3
        + ["Delivery is delayed again.", "Order arrived very late", "Courier delayed my package", "Shipping took too long"] * 3
        + ["Product quality is poor", "Item was damaged and broken", "Quality is bad for this price"] * 2
        + ["App is slow sometimes...", "Website is slow to load", "App crash on the home page"] * 1
        + ["Support agent was rude", "Customer service response was late"] * 1
        + ["Great experience!", "Love the new features!", "Excellent product, very happy", "Amazing and smooth app",
           "Fast delivery, thank you", "Easy to use and nice design", "Perfect, best service so far",
           "Very helpful support team"] * 5
        + ["Okay product", "App works as expected", "Average experience", "Received the order"] * 3
    )
    now = datetime.now()
    for _ in range(300):
        text = rnd.choice(texts)
        s, e, c = classify(text)
        when = now - timedelta(days=rnd.random() * 60, hours=rnd.random() * 6)
        conn.execute(
            "INSERT INTO feedback (customer,product,text,sentiment,emotion,category,created_at) VALUES (?,?,?,?,?,?,?)",
            (rnd.choice(names), rnd.choice(products), text, s, e, c, when.isoformat()),
        )


@app.on_event("startup")
def startup():
    init_db()
    init_auth()


# -------------------------------------------------------------------- models
class FeedbackIn(BaseModel):
    customer: str
    product: str = "Website"
    text: str


class ReviewInput(BaseModel):
    reviewed_sentiment: str
    reviewed_emotion: Optional[str] = None


def row_to_dict(r):
    sentiment = r["reviewed_sentiment"] or r["sentiment"]
    emotion = r["reviewed_emotion"] or r["emotion"]
    return {
        "id": r["id"],
        "customer": r["customer"],
        "product": r["product"],
        "text": r["text"],
        "sentiment": sentiment,
        "emotion": emotion,
        "ai_sentiment": r["sentiment"],
        "category": r["category"],
        "review_status": r["review_status"],
        "created_at": r["created_at"],
        "date": datetime.fromisoformat(r["created_at"]).strftime("%d %b").lstrip("0"),
    }


# ----------------------------------------------------------------- endpoints
@app.get("/")
def root():
    return {"app": "InsightLoop API", "docs": "/docs"}


@app.post("/feedback")
def add_feedback(item: FeedbackIn):
    text = item.text.strip()
    if not text or not item.customer.strip():
        raise HTTPException(400, "Customer name and feedback text are required")
    conn = get_conn()
    norm = re.sub(r"\W+", " ", text.lower()).strip()
    for r in conn.execute("SELECT id, text FROM feedback").fetchall():
        if re.sub(r"\W+", " ", r["text"].lower()).strip() == norm:
            conn.close()
            return {"duplicate": True, "message": "Similar feedback already exists", "duplicate_of": r["id"]}
    s, e, c = classify(text)
    cur = conn.execute(
        "INSERT INTO feedback (customer,product,text,sentiment,emotion,category,created_at) VALUES (?,?,?,?,?,?,?)",
        (item.customer.strip(), item.product, text, s, e, c, datetime.now().isoformat()),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return {"duplicate": False, "id": new_id, "sentiment": s, "emotion": e, "category": c}


# ------------------------------------------------------------- file upload
def _norm(text: str) -> str:
    return re.sub(r"\W+", " ", text.lower()).strip()


def parse_lines(text: str):
    """One feedback per line. Formats: 'Customer | Product | Feedback', 'Customer | Feedback' or just 'Feedback'."""
    items = []
    for line in text.splitlines():
        line = re.sub(r"^\s*\d+[\.\)]\s*", "", line.strip())
        if len(line) < 4:
            continue
        if line.lower().startswith("customer") and "feedback" in line.lower():
            continue  # header line
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 3:
            items.append((parts[0], parts[1], " ".join(parts[2:]), None))
        elif len(parts) == 2:
            items.append((parts[0], "Website", parts[1], None))
        else:
            items.append(("Anonymous", "Website", parts[0], None))
    return items


def parse_csv(text: str):
    rows = [r for r in csv.reader(io.StringIO(text)) if any(c.strip() for c in r)]
    if not rows:
        return []
    head = [h.strip().lower() for h in rows[0]]

    def find(names):
        for i, h in enumerate(head):
            if h in names:
                return i
        return None

    t_i = find({"feedback", "text", "comment", "review", "message"})
    items = []
    if t_i is not None:
        c_i = find({"customer", "name", "customer name"})
        p_i = find({"product", "channel"})
        d_i = find({"date", "created_at"})
        for r in rows[1:]:
            if t_i >= len(r) or not r[t_i].strip():
                continue
            get = lambda i, d: (r[i].strip() if i is not None and i < len(r) and r[i].strip() else d)
            items.append((get(c_i, "Anonymous"), get(p_i, "Website"), r[t_i].strip(), get(d_i, None)))
    else:  # no header row
        for r in rows:
            r = [c.strip() for c in r]
            if len(r) >= 3:
                items.append((r[0], r[1], ", ".join(r[2:]), None))
            elif len(r) == 2:
                items.append((r[0], "Website", r[1], None))
            elif r[0]:
                items.append(("Anonymous", "Website", r[0], None))
    return items


def parse_upload(filename: str, raw: bytes):
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(raw))
        return parse_lines("\n".join((p.extract_text() or "") for p in reader.pages))
    text = raw.decode("utf-8-sig", errors="ignore")
    if name.endswith(".csv"):
        return parse_csv(text)
    return parse_lines(text)


@app.post("/feedback/upload")
async def upload_feedback(file: UploadFile = File(...)):
    raw = await file.read()
    try:
        items = parse_upload(file.filename or "", raw)
    except Exception as exc:
        raise HTTPException(400, f"Could not read the file: {exc}")
    if not items:
        raise HTTPException(400, "No feedback found. Use one feedback per line, or a CSV with a 'feedback' column.")
    if len(items) > 5000:
        raise HTTPException(400, "Too many rows (max 5000 per upload)")

    conn = get_conn()
    seen = {_norm(r["text"]) for r in conn.execute("SELECT text FROM feedback")}
    added, duplicates = 0, 0
    totals = {"Positive": 0, "Neutral": 0, "Negative": 0}
    for customer, product, text, date in items:
        key = _norm(text)
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        s, e, c = classify(text)
        try:
            when = datetime.fromisoformat(date).isoformat() if date else datetime.now().isoformat()
        except ValueError:
            when = datetime.now().isoformat()
        conn.execute(
            "INSERT INTO feedback (customer,product,text,sentiment,emotion,category,created_at) VALUES (?,?,?,?,?,?,?)",
            (customer, product, text, s, e, c, when),
        )
        totals[s] += 1
        added += 1
    conn.commit()
    conn.close()
    return {"filename": file.filename, "found": len(items), "added": added,
            "duplicates_skipped": duplicates, "sentiment": totals}


@app.get("/feedback")
def list_feedback(q: str = "", status: str = "", limit: int = Query(200, le=1000)):
    conn = get_conn()
    sql, args = "SELECT * FROM feedback WHERE 1=1", []
    if q:
        sql += " AND (text LIKE ? OR customer LIKE ? OR product LIKE ? OR category LIKE ?)"
        args += [f"%{q}%"] * 4
    if status:
        sql += " AND review_status = ?"
        args.append(status.capitalize())
    sql += " ORDER BY created_at DESC LIMIT ?"
    args.append(limit)
    rows = conn.execute(sql, args).fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]


@app.put("/feedback/{feedback_id}/review")
def review_feedback(feedback_id: int, review: ReviewInput):
    if review.reviewed_sentiment not in ("Positive", "Neutral", "Negative"):
        raise HTTPException(400, "reviewed_sentiment must be Positive, Neutral or Negative")
    emotion = review.reviewed_emotion or {"Positive": "Happy", "Negative": "Frustrated", "Neutral": "Neutral"}[review.reviewed_sentiment]
    conn = get_conn()
    cur = conn.execute(
        "UPDATE feedback SET reviewed_sentiment=?, reviewed_emotion=?, review_status='Reviewed' WHERE id=?",
        (review.reviewed_sentiment, emotion, feedback_id),
    )
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        raise HTTPException(404, "Feedback not found")
    return {"message": "Feedback reviewed successfully", "feedback_id": feedback_id, "review_status": "Reviewed"}


def pct(part, whole):
    return round(part * 100 / whole) if whole else 0


def period_rows(conn, start, end):
    rows = conn.execute(
        "SELECT * FROM feedback WHERE created_at >= ? AND created_at < ?",
        (start.isoformat(), end.isoformat()),
    ).fetchall()
    return [row_to_dict(r) for r in rows]


def shares(rows):
    n = len(rows)
    return {k: pct(sum(1 for r in rows if r["sentiment"] == k), n) for k in ("Positive", "Negative", "Neutral")}


@app.get("/analytics")
def analytics(days: int = Query(30, ge=1, le=365)):
    conn = get_conn()
    now = datetime.now()
    start = now - timedelta(days=days)
    prev_start = start - timedelta(days=days)
    cur = period_rows(conn, start, now + timedelta(minutes=1))
    prev = period_rows(conn, prev_start, start)
    reviewed = conn.execute("SELECT COUNT(*) FROM feedback WHERE review_status='Reviewed'").fetchone()[0]
    pending = conn.execute("SELECT COUNT(*) FROM feedback WHERE review_status='Pending'").fetchone()[0]
    recent_rows = conn.execute("SELECT * FROM feedback ORDER BY created_at DESC LIMIT 5").fetchall()
    conn.close()

    total = len(cur)
    sh, psh = shares(cur), shares(prev)

    # 4 equal buckets for the trend chart
    step = timedelta(days=days / 4)
    trend = []
    for i in range(4):
        b0, b1 = start + step * i, start + step * (i + 1)
        bucket = [r for r in cur if b0.isoformat() <= r["created_at"] < b1.isoformat()]
        s = shares(bucket)
        trend.append({"label": f"Week {i + 1}", "count": len(bucket),
                      "positive": s["Positive"], "negative": s["Negative"], "neutral": s["Neutral"]})

    # issues = negative feedback grouped by category
    negs = [r for r in cur if r["sentiment"] == "Negative"]
    counts = {}
    for r in negs:
        counts[r["category"]] = counts.get(r["category"], 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)
    issues = [{"name": k, "count": v, "percent": pct(v, len(negs))} for k, v in ranked[:5]]

    recurring = [{"name": i["name"], "percent": i["percent"]} for i in issues[:3]]
    rest = 100 - sum(i["percent"] for i in recurring)
    if issues and rest > 0:
        recurring.append({"name": "Others", "percent": rest})

    top = issues[0]["name"] if issues else "Other"
    insight = (f"Many customers are reporting {top.lower()}. Consider {ADVICE.get(top, ADVICE['Other'])}."
               if issues else "No negative feedback in this period. Keep up the good work!")

    return {
        "days": days,
        "total": total,
        "total_change": round((total - len(prev)) * 100 / len(prev)) if prev else 0,
        "positive": sh["Positive"], "negative": sh["Negative"], "neutral": sh["Neutral"],
        "positive_change": sh["Positive"] - psh["Positive"],
        "negative_change": sh["Negative"] - psh["Negative"],
        "neutral_change": sh["Neutral"] - psh["Neutral"],
        "trend": trend,
        "issues": issues,
        "recurring": recurring,
        "insight": insight,
        "human_review": {"reviewed": reviewed, "pending": pending},
        "recent": [row_to_dict(r) for r in recent_rows],
    }


# ------------------------------------------------- analytics / insights / admin
@app.get("/analytics/breakdown")
def breakdown(days: int = Query(30, ge=1, le=365)):
    conn = get_conn()
    now = datetime.now()
    rows = period_rows(conn, now - timedelta(days=days), now + timedelta(minutes=1))
    last14 = period_rows(conn, now - timedelta(days=14), now + timedelta(minutes=1))
    all_rows = conn.execute("SELECT review_status, sentiment, reviewed_sentiment FROM feedback").fetchall()
    conn.close()

    def group(key):
        out = {}
        for r in rows:
            d = out.setdefault(r[key], {"Positive": 0, "Neutral": 0, "Negative": 0, "total": 0})
            d[r["sentiment"]] += 1
            d["total"] += 1
        return [{"name": k, **v} for k, v in sorted(out.items(), key=lambda kv: -kv[1]["total"])]

    emotions = {}
    for r in rows:
        emotions[r["emotion"]] = emotions.get(r["emotion"], 0) + 1

    daily = []
    for i in range(13, -1, -1):
        day = (now - timedelta(days=i)).date().isoformat()
        day_rows = [r for r in last14 if r["created_at"][:10] == day]
        daily.append({"day": (now - timedelta(days=i)).strftime("%d %b").lstrip("0"),
                      "total": len(day_rows),
                      "negative": sum(1 for r in day_rows if r["sentiment"] == "Negative")})

    reviewed = [r for r in all_rows if r["review_status"] == "Reviewed"]
    agree = sum(1 for r in reviewed if r["reviewed_sentiment"] == r["sentiment"])
    return {
        "days": days,
        "total": len(rows),
        "by_product": group("product"),
        "by_category": group("category"),
        "emotions": [{"name": k, "count": v} for k, v in sorted(emotions.items(), key=lambda kv: -kv[1])],
        "daily": daily,
        "review": {"reviewed": len(reviewed), "pending": len(all_rows) - len(reviewed),
                   "ai_accuracy": pct(agree, len(reviewed)) if reviewed else None},
    }


@app.get("/insights")
def insights():
    conn = get_conn()
    now = datetime.now()
    end = now + timedelta(minutes=1)
    cur = period_rows(conn, now - timedelta(days=30), end)
    prev = period_rows(conn, now - timedelta(days=60), now - timedelta(days=30))
    week = period_rows(conn, now - timedelta(days=7), end)
    before = period_rows(conn, now - timedelta(days=28), now - timedelta(days=7))
    conn.close()

    def neg(rows, cat):
        return sorted([r for r in rows if r["sentiment"] == "Negative" and r["category"] == cat],
                      key=lambda r: r["created_at"], reverse=True)

    cats = {r["category"] for r in cur if r["sentiment"] == "Negative"}
    total_neg = sum(1 for r in cur if r["sentiment"] == "Negative")
    items = []
    for c in cats:
        n, p = len(neg(cur, c)), len(neg(prev, c))
        share = pct(n, total_neg)
        trend = "rising" if n > p * 1.2 and n - p >= 2 else "falling" if p > n * 1.2 and p - n >= 2 else "stable"
        items.append({
            "category": c, "count": n, "previous_count": p, "share": share, "trend": trend,
            "priority": "High" if share >= 30 else "Medium" if share >= 15 else "Low",
            "recommendation": "Consider " + ADVICE.get(c, ADVICE["Other"]) + ".",
            "examples": [r["text"] for r in neg(cur, c)[:2]],
        })
    items.sort(key=lambda i: -i["count"])

    emerging = []
    for c in cats:
        w, avg = len(neg(week, c)), len(neg(before, c)) / 3
        if w >= 3 and w >= avg * 1.5:
            emerging.append({"category": c, "this_week": w, "weekly_average": round(avg, 1)})

    pos = pct(sum(1 for r in cur if r["sentiment"] == "Positive"), len(cur))
    summary = (f"Customer satisfaction is {pos}% over the last 30 days. "
               + (f"{items[0]['category']} is the biggest concern ({items[0]['share']}% of negative feedback)."
                  if items else "No negative feedback found."))
    return {"summary": summary, "issues": items, "emerging": emerging}


@app.post("/admin/clear")
def admin_clear():
    conn = get_conn()
    conn.execute("DELETE FROM feedback")
    conn.commit()
    conn.close()
    return {"message": "All feedback deleted"}


@app.post("/admin/seed")
def admin_seed():
    conn = get_conn()
    seed(conn)
    conn.commit()
    conn.close()
    return {"message": "Demo data added"}
