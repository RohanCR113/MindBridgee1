# MindBridge – Agentic AI for Mental Health Awareness & Suicide Prevention

Flask + Bootstrap 5 + Groq (open-source Llama models) web app.

## Run
```bash
python -m venv venv && source venv/bin/activate     # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # add your free GROQ_API_KEY
python app.py                                         # open http://127.0.0.1:5000
```
Without a key the app still works (rule-based safety + RAG tips), just with simpler replies.

## How it meets the objectives
| Objective | Implementation |
|---|---|
| Awareness & education | "Learn" library (filterable), breathing exercise |
| Early detection (RAG) | `rag.py` TF-IDF retrieval over a curated knowledge base feeds the LLM prompt; `safety.py` detects distress in chat and journals |
| Empathetic support | Groq Llama chat agent with a safety-first system prompt and disclaimers |
| Predict & prevent | `/api/insights`: exponential smoothing + trend gives a 3-day stress forecast, peak flag and preventive tips |
| Connect to humans | Always-visible helpline modal (India + international); consent-based trusted-contact alerts |

## Safety design
- High-risk language bypasses the LLM and returns a fixed crisis response with helplines.
- Alerts fire only with explicit opt-in. `maybe_alert()` in `app.py` logs the alert; add SMTP/Twilio there to actually send.
- Helpline numbers change: verify before deploying. Keyword detection is a basic screen, not a clinical tool. Have clinicians review before real-world use.

## Structure
app.py · rag.py · safety.py · templates/index.html · static/css/style.css · static/js/app.js
