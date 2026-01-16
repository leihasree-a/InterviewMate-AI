import json
import os
import re
import requests
from flask import Flask, render_template, request
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

app = Flask(__name__)

# ---------- Gemini API Function ----------
def get_gemini_response(prompt_text):
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": GEMINI_API_KEY
    }
    body = {
        "contents": [
            {"parts": [{"text": prompt_text}]}
        ]
    }

    response = requests.post(url, json=body, headers=headers)
    if response.status_code == 200:
        try:
            return response.json()["candidates"][0]["content"]["parts"][0]["text"]
        except:
            return ""
    return ""

# ---------- Robust JSON Extractor ----------
def extract_json(text):
    """
    Safely extract JSON object from Gemini response even if wrapped in text or markdown
    """
    if not text:
        return None

    # Remove markdown code blocks like ```json or ```
    text = re.sub(r"```json|```", "", text, flags=re.IGNORECASE).strip()

    # Track nested braces
    stack = []
    start_idx = None
    for i, c in enumerate(text):
        if c == '{':
            if start_idx is None:
                start_idx = i
            stack.append('{')
        elif c == '}':
            if stack:
                stack.pop()
                if not stack:  # matched all braces
                    try:
                        return json.loads(text[start_idx:i+1])
                    except:
                        return None
    return None

# ---------- Routes ----------
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/roles")
def roles():
    return render_template("role.html")

@app.route("/interview/<role>", methods=["GET", "POST"])
def interview(role):
    role_name = role.replace("-", " ").title()

    sample_questions = {
        "software": [
            "Explain the concept of object-oriented programming.",
            "What is a REST API?",
            "Describe a challenging coding problem you solved."
        ],
        "data-analyst": [
            "How do you handle missing data in a dataset?",
            "Explain the difference between SQL JOIN types.",
            "Describe a data project you worked on."
        ],
        "hr": [
            "How do you handle conflict in a team?",
            "Describe a time you motivated someone.",
            "What are the key traits of a good manager?"
        ]
    }

    question_list = sample_questions.get(role, ["Tell me about yourself"])

    # ✅ initialize everything
    feedback = None
    user_answer = ""
    selected_question = ""
    action = None   # 🔥 IMPORTANT FIX

    if request.method == "POST":
        action = request.form.get("action")
        user_answer = request.form.get("answer", "")
        selected_question = request.form.get("question", "")

    # ---------- Generate AI Question ----------
    if action == "generate":
        prompt = f"""
Generate ONE interview question for a {role_name} role.
Question should be clear, practical, and interview-focused.
Return ONLY the question text. No numbering. No explanation.
"""
        ai_question = get_gemini_response(prompt).strip()

        if ai_question:
            selected_question = ai_question
            question_list = [ai_question] + question_list

        user_answer = ""   # clear textarea
        feedback = None

    # ---------- Evaluate Answer ----------
    elif action == "evaluate" and user_answer and selected_question:
        prompt = f"""
You are an expert interview evaluator.
Respond in valid JSON only. Do not include explanations.


Use EXACTLY this format:
{{
  "score": "X/10",
  "strengths": ["point 1", "point 2"],
  "improvements": ["point 1", "point 2"],
  "improved_answer": "short improved answer (3-4 lines)",
  "tip": "one concise tip"
}}

Question: {selected_question}
Answer: {user_answer}

Respond ONLY with JSON.
"""
        raw_response = get_gemini_response(prompt)
        parsed = extract_json(raw_response)

# 🔁 retry once if failed
        if not parsed:
            raw_response = get_gemini_response(prompt)
            parsed = extract_json(raw_response)


        feedback = parsed if parsed else {
            "score": "N/A",
            "strengths": ["Unable to evaluate answer"],
            "improvements": ["Please try rephrasing your answer"],
            "improved_answer": "No improved answer available.",
            "tip": "Try giving a more structured response."
        }

    return render_template(
        "interview.html",
        role=role_name,
        questions=question_list,
        feedback=feedback,
        user_answer=user_answer,
        selected_question=selected_question
    )



if __name__ == "__main__":
    app.run(debug=True)
