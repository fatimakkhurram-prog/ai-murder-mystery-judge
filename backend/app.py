from flask_cors import CORS
import os
import psycopg2
from flask import Flask, jsonify, request

app = Flask(__name__)
CORS(app)


def get_db_connection():
    return psycopg2.connect(
        host=os.environ.get("DB_HOST", "db"),
        port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ.get("POSTGRES_DB", "detective_judge"),
        user=os.environ.get("POSTGRES_USER", "admin"),
        password=os.environ.get("POSTGRES_PASSWORD", "admin123"),
    )


def init_db():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS clues (
            id SERIAL PRIMARY KEY,
            suspect_name TEXT NOT NULL,
            clue_text TEXT NOT NULL,
            verdict TEXT NOT NULL,
            confidence_score INTEGER NOT NULL DEFAULT 5,
            reasoning TEXT NOT NULL DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        ALTER TABLE clues ADD COLUMN IF NOT EXISTS confidence_score INTEGER NOT NULL DEFAULT 5;
        ALTER TABLE clues ADD COLUMN IF NOT EXISTS reasoning TEXT NOT NULL DEFAULT '';
        ALTER TABLE clues ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;
    """)
    conn.commit()
    cur.close()
    conn.close()


def judge_clue(suspect_name: str, clue_text: str):
    text = (clue_text or "").strip().lower()
    score = 3
    reasons = []

    high_signal_keywords = [
        "blood", "fingerprint", "dna", "knife", "gun", "poison",
        "cctv", "camera", "alibi", "witness", "receipt", "message",
        "chat", "key", "glove", "footstep", "sharp", "ticket"
    ]
    location_time_keywords = [
        "room", "kitchen", "door", "window", "garden", "office",
        "midnight", "pm", "am", "clock", "stairs", "basement"
    ]

    if len(text) >= 25:
        score += 2
        reasons.append("Detailed description")
    elif len(text) >= 12:
        score += 1
        reasons.append("Moderate detail")

    matched_evidence = [k for k in high_signal_keywords if k in text]
    if matched_evidence:
        score += min(3, len(matched_evidence))
        reasons.append(f"Evidence terms: {', '.join(matched_evidence[:3])}")

    if any(k in text for k in location_time_keywords):
        score += 1
        reasons.append("Includes location/time context")

    if any(word in text for word in ["maybe", "guess", "rumor", "heard", "think"]):
        score -= 2
        reasons.append("Speculative phrasing")

    score = max(1, min(10, score))

    if score >= 8:
        verdict = "Strong clue"
    elif score >= 5:
        verdict = "Moderate clue"
    else:
        verdict = "Weak clue"

    reasoning = "; ".join(reasons) if reasons else "Basic statement with limited forensic detail"
    return score, verdict, reasoning


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "ok",
        "service": "detective-clue-judge-backend",
    })


@app.route("/clues", methods=["GET"])
def get_clues():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, suspect_name, clue_text, verdict, confidence_score, reasoning, created_at
        FROM clues
        ORDER BY id DESC;
        """
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()

    clues = [
        {
            "id": r[0],
            "suspect_name": r[1],
            "clue_text": r[2],
            "verdict": r[3],
            "confidence_score": r[4],
            "reasoning": r[5],
            "created_at": r[6].isoformat() if r[6] else None,
        }
        for r in rows
    ]
    return jsonify({"clues": clues})


@app.route("/clues", methods=["POST"])
def add_clue():
    data = request.get_json(silent=True) or {}
    suspect_name = (data.get("suspect_name") or "").strip()
    clue_text = (data.get("clue_text") or "").strip()

    if not suspect_name or not clue_text:
        return jsonify({"error": "suspect_name and clue_text are required"}), 400

    score, verdict, reasoning = judge_clue(suspect_name, clue_text)

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO clues (suspect_name, clue_text, verdict, confidence_score, reasoning)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING id, verdict, confidence_score, reasoning, created_at;
        """,
        (suspect_name, clue_text, verdict, score, reasoning),
    )
    inserted = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()

    return jsonify({
        "id": inserted[0],
        "suspect_name": suspect_name,
        "clue_text": clue_text,
        "verdict": inserted[1],
        "confidence_score": inserted[2],
        "reasoning": inserted[3],
        "created_at": inserted[4].isoformat() if inserted[4] else None,
    }), 201


@app.route("/clues/<int:clue_id>", methods=["DELETE"])
def delete_clue(clue_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM clues WHERE id = %s RETURNING id;", (clue_id,))
    deleted = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()

    if not deleted:
        return jsonify({"error": "Clue not found"}), 404
    return jsonify({"deleted_id": deleted[0]}), 200


init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)