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
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS clues (
            id SERIAL PRIMARY KEY,
            suspect_name TEXT NOT NULL,
            clue_text TEXT NOT NULL,
            verdict TEXT NOT NULL
        );
        """
    )
    conn.commit()
    cur.close()
    conn.close()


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
    cur.execute("SELECT id, suspect_name, clue_text, verdict FROM clues ORDER BY id DESC;")
    rows = cur.fetchall()
    cur.close()
    conn.close()

    clues = [
        {"id": r[0], "suspect_name": r[1], "clue_text": r[2], "verdict": r[3]}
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

    verdict = "Strong clue" if len(clue_text) >= 15 else "Needs more evidence"

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO clues (suspect_name, clue_text, verdict) VALUES (%s, %s, %s) RETURNING id, verdict;",
        (suspect_name, clue_text, verdict),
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
    }), 201


init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)