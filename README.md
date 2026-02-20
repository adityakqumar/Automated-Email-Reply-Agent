# 🤖 AI Automated Email Reply Agent

An AI-powered system that reads incoming emails, classifies intent, generates professional reply drafts, and supports human-in-the-loop approval before sending.

![Python](https://img.shields.io/badge/Python-3.11+-3776ab?style=flat-square&logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square&logo=fastapi)
![React](https://img.shields.io/badge/React-18-61dafb?style=flat-square&logo=react)
![SQLite](https://img.shields.io/badge/SQLite-3-003b57?style=flat-square&logo=sqlite)

---

## 🏗️ Architecture

```
┌─────────────┐     ┌──────────────────────────────────────┐
│  React UI   │────▶│  FastAPI Backend                     │
│  (Vite)     │◀────│                                      │
│  Port 5173  │     │  ┌────────────┐  ┌────────────────┐  │
└─────────────┘     │  │ Email      │  │ Intent         │  │
                    │  │ Parser     │──│ Classifier     │  │
                    │  └────────────┘  └────────────────┘  │
                    │  ┌────────────┐  ┌────────────────┐  │
                    │  │ Reply      │  │ Memory         │  │
                    │  │ Generator  │──│ Manager        │  │
                    │  └────────────┘  └────────────────┘  │
                    │         │                             │
                    │  ┌──────▼──────┐   ┌──────────────┐  │
                    │  │ SQLite DB   │   │ OpenAI API   │  │
                    │  └─────────────┘   └──────────────┘  │
                    │  Port 8000                           │
                    └──────────────────────────────────────┘
```

## ✨ Features

| Feature | Description |
|---|---|
| **Intent Classification** | LLM-based classification into 6 categories with confidence scores |
| **Reply Generation** | Professional replies with 3 tone options (formal, friendly, concise) |
| **Spam Detection** | Rule-based keyword filter + LLM classification |
| **Context Memory** | Retrieves past conversations for personalized replies |
| **Human-in-the-Loop** | Edit, approve, or regenerate before sending |
| **Feedback System** | Thumbs up/down rating for generated replies |
| **Email History** | Full log of processed emails with expandable details |
| **20 Test Emails** | Sample dataset covering all intent categories |

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+
- OpenAI API key (optional — falls back to rule-based/template system)

### 1. Clone & Configure

```bash
cd "Auto-email agent"

# Set up environment variables
cp backend/.env.example backend/.env
# Edit backend/.env and add your OPENAI_API_KEY
```

### 2. Start the Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Start the Frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** in your browser.

### 4. (Alternative) Docker

```bash
docker compose up --build
```

---

## 📁 Project Structure

```
Auto-email agent/
├── backend/
│   ├── app/
│   │   ├── main.py               # FastAPI routes
│   │   ├── config.py             # Environment config
│   │   ├── database.py           # SQLAlchemy models
│   │   ├── services/
│   │   │   ├── email_parser.py       # Parse & spam detect
│   │   │   ├── intent_classifier.py  # LLM classification
│   │   │   ├── reply_generator.py    # LLM reply generation
│   │   │   └── memory_manager.py     # Context retrieval
│   │   └── test_emails.json      # 20 sample emails
│   ├── requirements.txt
│   ├── .env / .env.example
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── App.jsx               # Main app + state
│   │   ├── index.css             # Design system
│   │   └── components/
│   │       ├── Header.jsx
│   │       ├── EmailInput.jsx
│   │       ├── ClassificationResult.jsx
│   │       ├── ReplyEditor.jsx
│   │       └── EmailHistory.jsx
│   ├── package.json
│   └── vite.config.js
├── docker-compose.yml
├── Dockerfile
└── README.md
```

## 🔌 API Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Health check |
| `POST` | `/api/process` | Full pipeline (classify + generate) |
| `POST` | `/api/classify` | Classify email intent only |
| `POST` | `/api/generate-reply` | Generate reply for given intent |
| `POST` | `/api/approve` | Approve/edit a reply |
| `POST` | `/api/regenerate` | Re-generate with different tone |
| `GET` | `/api/history` | Get email log history |
| `POST` | `/api/feedback` | Submit thumbs up/down |
| `GET` | `/api/test-emails` | Get sample email dataset |

## 🎯 Intent Categories

| Category | Examples |
|---|---|
| `job_inquiry` | Job applications, recruitment, hiring |
| `meeting_request` | Scheduling calls, appointments, calendar |
| `support_request` | Bug reports, help requests, issues |
| `sales` | Product offers, partnerships, demos |
| `spam` | Phishing, scams, unsolicited marketing |
| `other` | Personal emails, newsletters, misc |

## 🎨 Tone Options

- **🎩 Formal** — Professional, business-appropriate
- **😊 Friendly** — Warm and approachable
- **⚡ Concise** — Brief, to-the-point

## 📊 Evaluation

The project includes 20 test emails (`backend/app/test_emails.json`) with expected intents. To evaluate:

1. Load each sample email via the UI's quick-load pills
2. Compare the classified intent against `expected_intent`
3. Rate reply quality on:
   - **Relevance** (addresses email content)
   - **Tone** (matches selected tone)
   - **Completeness** (greeting + body + CTA + signature)
   - **Professionalism** (appropriate language)

## 🚢 Deployment

### Render
1. Push to a GitHub repository
2. Create a new **Web Service** on Render
3. Set build command: `pip install -r backend/requirements.txt`
4. Set start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Add `OPENAI_API_KEY` in environment variables

### Streamlit Cloud (for Streamlit variant)
Not applicable — this project uses React + FastAPI.

---

## 📝 License

MIT — built for educational and demonstration purposes.
