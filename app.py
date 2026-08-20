"""
CodeAlpha Cloud Computing Internship — Task 1
Data Redundancy Removal System
------------------------------------------------
A cloud-ready web system that:
  1. Validates incoming data records against the existing database.
  2. Classifies each new record as UNIQUE, REDUNDANT (exact duplicate),
     or FALSE POSITIVE / NEAR-DUPLICATE (highly similar but not identical).
  3. Prevents duplicate records from being stored.
  4. Appends only unique, verified entries to the database.
  5. Keeps a rejection log so admins can audit what was blocked and why.

Tech: Flask + SQLite (via Python's built-in sqlite3 — no extra DB driver
needed locally, and trivially portable to any cloud SQL service by
swapping get_db() for a cloud connector).
"""

import hashlib
import difflib
import sqlite3
import uuid
from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, g

app = Flask(__name__)
app.secret_key = "codealpha-task1-secret"  # replace with env var in production

DATABASE = "redundancy.db"
SIMILARITY_THRESHOLD = 0.90  # near-duplicate cutoff


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    conn = sqlite3.connect(DATABASE)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS record (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        record_id TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT NOT NULL,
        normalized_hash TEXT UNIQUE NOT NULL,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS rejection_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT, email TEXT, phone TEXT,
        reason TEXT,
        matched_record_id TEXT,
        similarity_score REAL,
        created_at TEXT NOT NULL
    );
    """)
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Core redundancy-detection logic
# ---------------------------------------------------------------------------
def normalize(name, email, phone):
    return f"{name.strip().lower()}|{email.strip().lower()}|{phone.strip()}"


def record_hash(normalized_str):
    return hashlib.sha256(normalized_str.encode("utf-8")).hexdigest()


def similarity(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def classify_record(name, email, phone):
    db = get_db()
    norm = normalize(name, email, phone)
    h = record_hash(norm)

    # 1. Exact duplicate check (hash match) -> REDUNDANT
    exact = db.execute("SELECT * FROM record WHERE normalized_hash = ?", (h,)).fetchone()
    if exact:
        return "REDUNDANT", {"matched_record_id": exact["record_id"], "similarity_score": 1.0}

    # 2. Fuzzy / near-duplicate check against all existing records
    best_match = None
    best_score = 0.0
    for existing in db.execute("SELECT * FROM record").fetchall():
        existing_norm = normalize(existing["name"], existing["email"], existing["phone"])
        score = similarity(norm, existing_norm)
        if score > best_score:
            best_score = score
            best_match = existing

    if best_match and best_score >= SIMILARITY_THRESHOLD:
        return "FALSE_POSITIVE", {
            "matched_record_id": best_match["record_id"],
            "similarity_score": round(best_score, 4),
        }

    # 3. Genuinely new/unique record
    return "UNIQUE", {"normalized_hash": h}


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    db = get_db()
    records = db.execute("SELECT * FROM record ORDER BY created_at DESC").fetchall()
    rejections = db.execute(
        "SELECT * FROM rejection_log ORDER BY created_at DESC LIMIT 20"
    ).fetchall()
    rejected_total = db.execute("SELECT COUNT(*) c FROM rejection_log").fetchone()["c"]
    return render_template("index.html", records=records, rejections=rejections,
                            total=len(records), rejected_total=rejected_total)


@app.route("/add", methods=["POST"])
def add_record():
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    phone = request.form.get("phone", "").strip()

    if not name or not email or not phone:
        flash("All fields are required.", "error")
        return redirect(url_for("index"))

    decision, details = classify_record(name, email, phone)
    db = get_db()
    now = datetime.utcnow().isoformat()

    if decision == "UNIQUE":
        rid = str(uuid.uuid4())
        db.execute(
            "INSERT INTO record (record_id, name, email, phone, normalized_hash, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (rid, name, email, phone, details["normalized_hash"], now),
        )
        db.commit()
        flash(f"✅ Record added as UNIQUE (id: {rid[:8]}).", "success")
    else:
        db.execute(
            "INSERT INTO rejection_log (name, email, phone, reason, matched_record_id, "
            "similarity_score, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name, email, phone, decision, details["matched_record_id"],
             details["similarity_score"], now),
        )
        db.commit()
        if decision == "REDUNDANT":
            flash("🚫 Rejected — exact duplicate of an existing record.", "error")
        else:
            flash(f"⚠️ Rejected — {round(details['similarity_score']*100,1)}% similar to an "
                  f"existing record (near-duplicate / false positive).", "warning")

    return redirect(url_for("index"))


@app.route("/api/records", methods=["GET"])
def api_records():
    db = get_db()
    records = db.execute("SELECT * FROM record").fetchall()
    return jsonify([dict(r) for r in records])


@app.route("/api/check", methods=["POST"])
def api_check():
    data = request.get_json(force=True)
    decision, details = classify_record(
        data.get("name", ""), data.get("email", ""), data.get("phone", "")
    )
    return jsonify({"decision": decision, "details": details})


@app.route("/reset", methods=["POST"])
def reset_db():
    db = get_db()
    db.execute("DELETE FROM record")
    db.execute("DELETE FROM rejection_log")
    db.commit()
    flash("Database reset.", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="0.0.0.0", port=5000)
