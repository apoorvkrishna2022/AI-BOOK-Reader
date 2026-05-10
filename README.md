# AI Book Learning Platform

Transform uploaded PDF textbooks into AI-tutored learning environments.

## Overview

Upload any PDF textbook → review/edit the table of contents → the platform creates interactive learning modules → study with a Socratic AI tutor chapter by chapter.

```
Frontend (React + Vite)  ←→  Backend (FastAPI + Python)  ←→  MongoDB + Anthropic API
     :5173                        :8000
```

---

## Prerequisites

| Tool | Version | Install |
|---|---|---|
| Node.js | 18+ | https://nodejs.org |
| Python | 3.11+ | https://python.org |
| UV | latest | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| MongoDB | 6+ | https://www.mongodb.com/docs/manual/installation/ |

---

## Backend Setup

```bash
cd backend
```

### 1. Copy and fill in environment variables

```bash
cp .env.example .env
```

Edit `.env` and set the required values:

```env
# Required — get from https://console.anthropic.com
ANTHROPIC_API_KEY=sk-ant-...

# Required — a long random string for signing JWTs
JWT_SECRET_KEY=your-secret-key-here

# MongoDB (local default works out of the box)
MONGO_URI=mongodb://localhost:27017
MONGO_DB_NAME=book_tutor

# Optional tuning
ANTHROPIC_MODEL=claude-sonnet-4-6
MAX_UPLOAD_BYTES=52428800
```

### 2. Install dependencies

```bash
uv sync
```

### 3. Start the dev server

```bash
uv run uvicorn app.main:app --reload --port 8000
```

API is now available at **http://localhost:8000**  
Interactive docs at **http://localhost:8000/docs**

### Running tests

```bash
uv run pytest                          # all tests
uv run pytest tests/test_books.py -v   # single file
uv run pytest -x --tb=short            # stop on first failure
```

---

## Frontend Setup

```bash
cd frontend
```

### 1. Copy and fill in environment variables

```bash
cp .env.example .env
```

Edit `.env`:

```env
VITE_API_BASE_URL=http://localhost:8000
```

### 2. Install dependencies

```bash
npm install
```

### 3. Start the dev server

```bash
npm run dev
```

App is now available at **http://localhost:5173**

### Other commands

```bash
npm run build      # production build → dist/
npm test           # unit tests (Vitest)
npm run lint       # ESLint
```

---

## Project Structure

```
capestone_project/
├── backend/
│   ├── app/
│   │   ├── api/          # FastAPI routers (books, modules, auth)
│   │   ├── auth/         # JWT authentication
│   │   ├── db/           # MongoDB repositories
│   │   ├── models/       # Pydantic models
│   │   ├── services/     # Business logic (ingestion, tutor agent, PDF)
│   │   └── main.py       # App entrypoint
│   ├── tests/
│   ├── pyproject.toml
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api/          # API client functions
│   │   ├── auth/         # Auth context + hooks
│   │   ├── components/   # Reusable UI components
│   │   ├── hooks/        # Custom React hooks
│   │   ├── pages/        # Route-level page components
│   │   └── types/        # TypeScript type definitions
│   ├── package.json
│   └── .env.example
├── ARCHITECTURE.md       # Full technical blueprint
├── PRD.md                # Product requirements
└── Project.md            # Original product specification
```

---

## Key Flows

1. **Upload** — `POST /books` uploads a PDF and triggers async TOC extraction
2. **Review** — navigate to `/books/:id/review` to see/edit the extracted TOC in a split-panel (PDF + editor)
3. **Process** — click "Process Book" to create learning modules from the approved TOC
4. **Study** — browse modules in `/books/:id`, open one to chat with the AI tutor

---

## Environment Variables Reference

### Backend (`.env`)

| Variable | Required | Default | Description |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | ✅ | — | Anthropic API key |
| `JWT_SECRET_KEY` | ✅ | — | Secret for signing JWTs |
| `MONGO_URI` | ✅ | `mongodb://localhost:27017` | MongoDB connection string |
| `MONGO_DB_NAME` | — | `book_tutor` | Database name |
| `ANTHROPIC_MODEL` | — | `claude-sonnet-4-6` | Claude model ID |
| `JWT_ALGORITHM` | — | `HS256` | JWT signing algorithm |
| `MAX_UPLOAD_BYTES` | — | `52428800` (50 MB) | Max PDF upload size |
| `MAX_CONVERSATION_PAIRS` | — | `40` | Conversation history cap |
| `RECAP_THRESHOLD_HOURS` | — | `24` | Hours before recap is generated |
| `AI_REQUEST_TIMEOUT_SECONDS` | — | `60` | Anthropic request timeout |

### Frontend (`.env`)

| Variable | Required | Default | Description |
|---|---|---|---|
| `VITE_API_BASE_URL` | ✅ | — | Backend API base URL |
