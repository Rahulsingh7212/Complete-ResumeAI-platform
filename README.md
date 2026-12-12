# ResumeAI — AI-Powered SaaS Resume Analysis Platform

> An AI-powered SaaS platform that analyzes resumes, scores them, identifies skill gaps, and provides actionable improvement suggestions — powered by Google Gemini.

![Next.js](https://img.shields.io/badge/Next.js-15-black)
![FastAPI](https://img.shields.io/badge/FastAPI-0.136-green)
![Gemini](https://img.shields.io/badge/Gemini-3.5%20Flash%20Lite-blue)

---

## 🚀 Live Demo

**Frontend:** [https://complete-resume-ai-platform-p8kt-3ibsr9itj.vercel.app/](https://complete-resume-ai-platform-p8kt-3ibsr9itj.vercel.app/)
**Backend API:** [https://complete-resumeai-platform-production.up.railway.app/](https://complete-resumeai-platform-production.up.railway.app/)

---

## 📸 Screenshots

| Landing Page | Dashboard |
|---|---|
| ![Landing page](image.png) | ![Dashboard](image-1.png) |

| AI Analysis (Streaming) | Score Trend Chart |
|---|---|
| ![AI analysis](image-2.png) | ![Score trend](image-3.png) |

| Keyword Gap Analysis | PDF Export |
|---|---|
| ![Keyword gaps](image-4.png) | ![PDF export](image-5.png) |

---

## 🏗 Architecture

```text
┌─────────────────────────────────────────────┐
│                CLIENT LAYER                 │
├─────────────────────────────────────────────┤
│ Next.js 15 (App Router)                     │
│ React Dropzone • Recharts • jsPDF           │
│ NextAuth.js • SSE Client                    │
└─────────────────┬───────────────────────────┘
                  │ REST / JWT / SSE
                  ▼
┌─────────────────────────────────────────────┐
│               FASTAPI BACKEND               │
├─────────────────────────────────────────────┤
│ JWT Authentication                          │
│ Rate Limiting                               │
│ PDF Extraction (pdfplumber)                 │
│ Gemini 3.5 Flash-Lite Analysis                   │
│ Cloudinary Integration                      │
└───────┬─────────────────┬───────────────────┘
        │                 │
        ▼                 ▼
┌──────────────┐   ┌──────────────┐
│ PostgreSQL   │   │ MongoDB      │
│ (Supabase)   │   │ (Atlas)      │
├──────────────┤   ├──────────────┤
│ Users        │   │ Resumes      │
│ Plans        │   │ Analyses     │
│ Rate Limits  │   │              │
└──────────────┘   └──────────────┘
        │
        ▼
┌──────────────┐
│ Cloudinary   │
├──────────────┤
│ PDF Storage  │
└──────────────┘
```

---

## 🧰 Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 15, TypeScript, Tailwind CSS, React Dropzone |
| Charts | Recharts |
| Auth | JWT + NextAuth.js (Google OAuth) |
| Backend | FastAPI, Python 3.11 |
| AI | Google Gemini 3.5 Flash-Lite |
| Database | PostgreSQL (Supabase) + MongoDB Atlas |
| Storage | Cloudinary |
| PDF Parse | pdfplumber |
| PDF Export | jsPDF |
| Deployment | Vercel (frontend) + Railway (backend) |
| Load Testing | Locust |
| Containers | Docker Compose |

---

## 📂 Project Structure

```text
Complete-ResumeAI-platform/
├── frontend/ # Next.js 15 App
│ ├── src/
│ │ ├── api/ # API client functions
│ │ ├── app/ # App Router pages
│ │ │ ├── dashboard/
│ │ │ │ ├── analytics/ # Analytics page
│ │ │ │ └── resume/[id]/ # Resume detail
│ │ │ ├── login/
│ │ │ └── register/
│ │ ├── components/ # React components
│ │ ├── hooks/ # Custom hooks
│ │ ├── lib/ # Axios config
│ │ ├── types/ # TypeScript types
│ │ └── utils/ # Export PDF, etc.
│ └── package.json
│
├── backend/ # FastAPI App
│ ├── app/
│ │ ├── auth/ # JWT, security, dependencies
│ │ ├── config/ # DB, MongoDB, settings
│ │ ├── models/ # SQLAlchemy models
│ │ ├── routes/ # API endpoints
│ │ ├── schemas/ # Pydantic schemas
│ │ └── utils/ # PDF parser, prompts, rate limit
│ ├── requirements.txt
│ └── Dockerfile
│
├── loadtest/ # Locust load tests
│ ├── locustfile.py
│ └── RESULTS.md
│
├── docker-compose.yml # Local dev environment
└── README.md
```



---

## ⚡ Getting Started

### Prerequisites

- Node.js 20+
- Python 3.11+
- PostgreSQL (or Supabase account)
- MongoDB (or Atlas account)
- Cloudinary account (free)
- Google Gemini API key (free)
- Google OAuth credentials (optional)

### Docker Compose

```bash
git clone https://github.com/Rahulsingh7212/Complete-ResumeAI-platform.git
cd Complete-ResumeAI-platform
cp .env.example .env
```

Fill in the Cloudinary and Gemini credentials. Generate two independent signing secrets with `openssl rand -hex 32`, one for `SECRET_KEY` and one for `NEXTAUTH_SECRET`. Run `docker compose up --build` and open http://localhost:3000.

### Run the services separately

From the repository root, start the backend in one terminal.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Set the credentials in .env before starting the server.
uvicorn app.main:app --reload
```

Start the frontend in another terminal.

```bash
cd frontend
cp .env.example .env.local
npm ci
npm run dev
```

The backend defaults to a local SQLite user database. Set `DATABASE_URL` for PostgreSQL and `MONGODB_URI` for resume and analysis storage. Set `GEMINI_MODEL` to select a different model available to your API key. For a hosted frontend, set `NEXT_PUBLIC_API_URL` before building and set the backend's `CORS_ORIGINS` to a JSON list of allowed frontend origins.

For Google sign-in, set the same `GOOGLE_CLIENT_ID` on both services and `GOOGLE_CLIENT_SECRET` on the frontend. Register `<NEXTAUTH_URL>/api/auth/callback/google` as an authorized redirect URI. Email/password sign-in works independently. Changing either signing secret requires affected users to sign in again.

Run backend regression tests with `python -m unittest discover -s tests` from `backend/`. Run `npm run lint` and `npm run build` from `frontend/`.
