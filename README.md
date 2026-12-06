# AI-Proctored Technical Assessment & Interview Platform

An enterprise-grade, AI-powered technical assessment platform combining adaptive technical interviewing (powered by **LangGraph** & **Google Gemini 3.1 Pro**) with real-time browser & webcam AI proctoring (**Face-API.js**, speech/tab-switching monitoring).

## ✨ Key Features
- **Adaptive AI Interviewing**: Dynamic conversational questions that adapt to the candidate's language and experience level.
- **Configurable Exams**: Admins can customize the number of main questions, follow-ups, and set a time limit (expiration) for each unique exam link.
- **One-Time Secure Links**: Exam links are single-use. Once started or expired, they cannot be accessed again. In-memory tokens prevent unauthorized REST endpoint access.
- **Real-time AI Proctoring**: Face tracking, tab-switching detection, and developer-tools monitoring.

---

## 🚀 Quick Start: Run Anywhere (Docker Option with `uv` - Recommended)

To run the entire stack (FastAPI backend + Vite frontend) with a single command on **any machine** (Windows, Linux, macOS, or Cloud):

```bash
# 1. Copy environment template and set your Gemini API Key, Gemini Model and Database URL
cp backend/.env.example backend/.env
# (Edit backend/.env to insert your GOOGLE_API_KEY / GEMINI_API_KEY.
# For persistent SQLite storage in Docker, use DATABASE_URL=sqlite:////app/data/dev.db.)

# 2. Launch all containers (the backend automatically uses multi-stage uv dependency caching and installation)
docker compose up --build
```

Once running, access the platform:
- **Frontend Application**: http://localhost:5173
- **Backend API & Docs (Swagger UI)**: http://localhost:8000/docs
- **Health Check Ping**: http://localhost:8000/health

---

## 1. Prerequisites & System Requirements

Before getting started with local development without Docker, ensure you have the following installed on your system:

- **Python**: `3.12` or higher
- **uv**: Installed via `python -m pip install uv` or official standalone installer (`curl -LsSf https://astral.sh/uv/install.sh | sh` / `irm https://astral.sh/uv/install.ps1 | iex`)
- **Docker & Docker Compose**: (Optional, required only if running containerized deployment via `docker-compose.yml`)
- **Node.js**: `v20.0.0` or higher (LTS v24 recommended)
- **npm**: `v9.0.0` or higher (bundled with Node.js)
- **FFmpeg**: (Optional, required only if using local `faster-whisper` STT instead of Gemini API for transcription). Must be installed and accessible in your system's PATH.
- **API Key**: A valid [Google Gemini API Key](https://aistudio.google.com/app/apikey) (`GEMINI_API_KEY`)

---

## 2. Installation & Setup Instructions

### Backend Setup (Python / FastAPI with `uv`)

1. **Navigate to the `backend` directory**:
   ```bash
   cd backend
   ```

2. **Install Dependencies using `uv`**:
   If you don't have `uv` installed yet, install it first:
   - **Windows (PowerShell)**:
     ```powershell
     powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
     ```
   - **Linux / macOS**:
     ```bash
     curl -LsSf https://astral.sh/uv/install.sh | sh
     ```
   *(Note: After installing `uv`, **restart your terminal** or run `$env:PATH = "$HOME\.local\bin;$env:PATH"` in PowerShell so your shell recognizes the `uv` command.)*

   Then, sync all dependencies (including dev tools):
   ```bash
   uv sync --extra dev
   ```
   *(Note: `uv sync` will automatically create the `.venv` virtual environment and download the required Python version if needed. If you only plan to use the Gemini STT provider, you can safely ignore any warnings related to `torch` or `faster-whisper`.)*

   If you use PostgreSQL instead of SQLite, install its database driver as well:
   ```bash
   uv sync --extra dev --extra prod
   ```

3. **Configure Environment Variables and Database**:
   Copy `.env.example` to `.env` and configure your Google Gemini API key:
   - **Windows (PowerShell)**:
     ```powershell
     Copy-Item .env.example .env
     ```
   - **Linux / macOS**:
     ```bash
     cp .env.example .env
     ```
   Open `backend/.env` and set your key. SQLite is the default and needs no separate database server; its relative file path is resolved from the `backend` directory. For PostgreSQL, create the database first and set `DATABASE_URL` to its connection URL:
   ```ini
   GEMINI_API_KEY="your_google_gemini_api_key_here"
   GEMINI_MODEL="gemini-3.1-flash-lite"
   DATABASE_URL="sqlite:///./dev.db" # Or postgresql://user:pass@localhost:5432/dbname
   JWT_SECRET_KEY="super_secret_key_that_is_at_least_32_bytes_long_for_hs256"
   PREVIOUS_QUESTIONS_LIMIT=50 # The number of past questions (per language/experience) to provide to the LLM to prevent it from repeating questions globally.
   LIVE_TRANSCRIPTION_ENABLED=true
   SPEECH_TO_TEXT_PROVIDER=gemini # Use "gemini" for cloud API (default) or "local" for faster-whisper on-premise
   ```

4. **Database Migrations**:
   The backend uses **SQLAlchemy** and **Alembic** to manage database schemas (`candidates`, `exam_sessions`, `exam_qa`, `proctoring_logs`).
   
   Run this from the `backend` directory after setting `DATABASE_URL` in `backend/.env`. `uv run` uses the project's virtual environment, so you do not need to activate it or install the `alembic` command globally:
     ```bash
     uv run alembic upgrade head
     ```
   The same command works for SQLite and PostgreSQL. When running with Docker Compose, the backend applies migrations automatically at container startup.

   To create a new migration after model changes:
     ```bash
     uv run alembic revision --autogenerate -m "Add new column or table"
     uv run alembic upgrade head
     ```

5. **Create an Admin User**:
   To access the admin dashboard, you need to create an initial admin user account. You can use the provided script to do this:
   ```bash
   uv run python create_admin.py --email admin@example.com --password "your_secure_password"
   ```

---

### Frontend Setup (React / TypeScript / Vite)

1. **Navigate to the `frontend` directory**:
   ```bash
   cd frontend
   ```

2. **Install Node Dependencies**:
   ```bash
   npm install
   ```

3. **Verify ML Model Assets**:
   The client-side face detection models are stored under `frontend/public/models/`. If you need to re-fetch or update them:
   ```bash
   node download_models.cjs
   ```

---

## 3. Starting the Backend Server (Port `8000`)

To run the FastAPI backend server with hot-reloading enabled using `uv`:

```bash
cd backend
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Once running, access:
- **Backend API Docs (Swagger UI)**: http://127.0.0.1:8000/docs
- **Health Check Ping**: http://127.0.0.1:8000/api/ping

---

## 4. Starting the Frontend Server (Port `5173`)

To run the Vite frontend development server:

- **Windows / Linux / macOS**:
  ```bash
  cd frontend
  npm run dev
  ```

Once running, access the web interface at:
- **Frontend App**: http://localhost:5173

---

## 5. Running Automated Tests

### Backend Unit & Integration Tests (Pytest)
```bash
cd backend
uv run pytest tests/ -v
```

### Frontend Unit Tests (Vitest)
```bash
cd frontend
npm test -- --run
```
