"""
Enterprise AI Support Chatbot
- OpenAI GPT for natural language understanding
- Multi-turn conversation memory
- Intent detection and smart escalation
- REST API for integration with any frontend or CRM
"""

from flask import Flask, request, jsonify
from openai import OpenAI
import os
import uuid
import logging
from datetime import datetime

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

# In-memory session store (replace with Redis in production)
sessions = {}

SYSTEM_PROMPT = """
You are an enterprise customer support AI assistant. 
Your job is to help customers with Sales, Technical Support, and Billing queries.
Be concise, professional, and friendly.
If the customer is frustrated or the issue is complex, recommend escalation to a human agent.
Never make up information. If you don't know, say so clearly.
"""


# ─────────────────────────────────────────────
# START SESSION
# ─────────────────────────────────────────────
@app.route("/chat/start", methods=["POST"])
def start_session():
    session_id = str(uuid.uuid4())
    sessions[session_id] = {
        "history": [],
        "created_at": datetime.utcnow().isoformat(),
        "escalated": False
    }
    logging.info(f"Session started: {session_id}")
    return jsonify({"session_id": session_id, "message": "Hello! How can I help you today?"}), 200


# ─────────────────────────────────────────────
# SEND MESSAGE
# ─────────────────────────────────────────────
@app.route("/chat/message", methods=["POST"])
def send_message():
    data = request.get_json()
    session_id = data.get("session_id")
    user_message = data.get("message", "").strip()

    if not session_id or session_id not in sessions:
        return jsonify({"error": "Invalid or expired session. Please start a new session."}), 400

    if not user_message:
        return jsonify({"error": "Message cannot be empty."}), 400

    session = sessions[session_id]

    # Add user message to history
    session["history"].append({"role": "user", "content": user_message})

    # Build messages for GPT
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + session["history"]

    try:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=messages,
            max_tokens=300,
            temperature=0.7
        )
        reply = response.choices[0].message.content.strip()

        # Add assistant reply to history
        session["history"].append({"role": "assistant", "content": reply})

        # Check if escalation is needed
        escalate = should_escalate(user_message, reply)
        if escalate:
            session["escalated"] = True

        logging.info(f"[{session_id}] User: {user_message} | Bot: {reply}")

        return jsonify({
            "session_id": session_id,
            "reply": reply,
            "escalate": escalate
        }), 200

    except Exception as e:
        logging.error(f"GPT error: {e}")
        return jsonify({"error": "Something went wrong. Please try again."}), 500


# ─────────────────────────────────────────────
# ESCALATION DETECTION
# ─────────────────────────────────────────────
def should_escalate(user_message: str, bot_reply: str) -> bool:
    escalation_keywords = [
        "frustrated", "angry", "unacceptable", "speak to human",
        "real person", "manager", "escalate", "not working", "refund"
    ]
    combined = (user_message + " " + bot_reply).lower()
    return any(keyword in combined for keyword in escalation_keywords)


# ─────────────────────────────────────────────
# GET CONVERSATION HISTORY
# ─────────────────────────────────────────────
@app.route("/chat/history/<session_id>", methods=["GET"])
def get_history(session_id):
    if session_id not in sessions:
        return jsonify({"error": "Session not found."}), 404
    return jsonify(sessions[session_id]), 200


# ─────────────────────────────────────────────
# END SESSION
# ─────────────────────────────────────────────
@app.route("/chat/end", methods=["POST"])
def end_session():
    data = request.get_json()
    session_id = data.get("session_id")
    if session_id in sessions:
        del sessions[session_id]
        return jsonify({"message": "Session ended."}), 200
    return jsonify({"error": "Session not found."}), 404


# ─────────────────────────────────────────────
# HEALTH CHECK
# ─────────────────────────────────────────────
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "timestamp": datetime.utcnow().isoformat()}), 200


if __name__ == "__main__":
    app.run(debug=True, port=5001)
