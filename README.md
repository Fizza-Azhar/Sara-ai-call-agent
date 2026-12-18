# Sara – AI Call Agent (FYP)

AI voice agent for an e-commerce clothing store, with a live agent dashboard for human handoff.

**Tech stack:** Python, Flask, Flask-SocketIO, Groq (Llama 3.3 70B), RAG over an FAQ PDF + SQLite, Twilio (voice), ElevenLabs (TTS), ngrok.

## Project structure

```
backend/              Flask + Socket.IO server (dashboard API, handoff endpoints)
  app.py
  requirements.txt
  test_handoff.py     sends a sample handoff to the running server
frontend/
  templates/          dashboard pages served by Flask (index.html, login.html)
notebooks/            AI pipeline notebooks (written for Kaggle)
  notebookRag.ipynb       RAG answering service (FAQ PDF + orders DB)
  notebookllama.ipynb     intent classification service
  notebooktwilio.ipynb    Twilio voice call flow (STT / TTS)
data/
  ecommerce.db        sample orders/products database (dummy data)
  ecommerce_faq.pdf   FAQ document used by RAG
```

## Run the dashboard

```bash
cd backend
pip install -r requirements.txt
export SECRET_KEY="change-me"      # Windows (cmd): set SECRET_KEY=change-me
python app.py
```

Open http://localhost:5000. Run the server from inside `backend/`: the call logs
(`call_logs.csv`, `ai_calls.csv`, `feedback_data.csv`) are written to the current folder
and are git-ignored.

**Demo logins** (local demo only, change before any real deployment):

| Username | Password |
|----------|----------|
| admin    | admin123 |
| agent    | agent123 |

To send a test handoff while the server is running:

```bash
pip install requests
python test_handoff.py
```

## Notebooks

The notebooks were developed on Kaggle. To run them elsewhere, update `DB_PATH` and
`PDF_PATH` to point to `data/ecommerce.db` and `data/ecommerce_faq.pdf`.

They contain placeholders such as `YOUR_GROQ_API_KEY`, `YOUR_NGROK_AUTH_TOKEN`, `YOUR_NGROK_URL`,
`YOUR_TWILIO_ACCOUNT_SID`, `YOUR_TWILIO_AUTH_TOKEN`, `YOUR_ELEVENLABS_API_KEY`,
`YOUR_N8N_WEBHOOK_URL` and phone number placeholders (`YOUR_TWILIO_PHONE_NUMBER`,
`YOUR_HUMAN_AGENT_PHONE_NUMBER`, `YOUR_VERIFIED_PHONE_NUMBER`).
Replace them with your own values before running. **Never commit real keys.**

## License

MIT – see the [LICENSE](LICENSE) file.
