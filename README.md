# CineDub AI — Professional AI-Powered Movie Language Converter

Upload any movie, select a target language, convert with AI translation and multi-speaker dubbing, and download the complete movie with **original video quality preserved** (`-c:v copy` by default).

## Architecture

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Lucide React, React Router, Axios (14 complete pages)
- **Backend**: Python FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic, JWT + bcrypt auth
- **Media Engine**: FFmpeg & FFprobe with dedicated **Original Video Quality Preservation Engine**
- **AI Pipeline (Modular Providers)**:
  - **STT**: `faster-whisper` (local GPU/CPU) or OpenAI Whisper API (`whisper-1`)
  - **Speaker Diarization**: `pyannote.audio` (requires HuggingFace token; GPU recommended) or acoustic pause estimator
  - **Translation**: OpenAI-compatible LLM, Google Gemini API, or self-hosted LibreTranslate
  - **TTS**: ElevenLabs (paid API), Azure Speech (paid API), or `edge-tts` (free neural TTS requiring internet)
  - **Background Preservation**: Optional Demucs `htdemucs` source separation (GPU recommended) with FFmpeg center-attenuation fallback + EBU R128 loudness normalization
- **Storage**: AWS S3 / Cloudflare R2 (presigned URLs) or local disk with HMAC-signed expiring URLs
- **Workers**: Celery + Redis for production; in-process thread pool (`USE_LOCAL_WORKER=true`) for local single-machine testing

## Quick Start (Local Development)

### 1. Prerequisites
- Python 3.11+
- Node.js 20+
- **FFmpeg & FFprobe** installed and on `PATH` (required for media inspection, audio extraction, mixing, and stream-copy rendering)
  - Windows: `winget install Gyan.FFmpeg`
  - macOS: `brew install ffmpeg`
  - Ubuntu/Debian: `sudo apt install ffmpeg`

### 2. Configure Environment
```bash
cp .env.example .env
```
Set your AI API keys in `.env`:
- **Free/Low-cost local testing**: Install `faster-whisper` + `edge-tts` + set `TRANSLATION_PROVIDER=gemini` with `GEMINI_API_KEY` (or `openai` with `OPENAI_API_KEY`, or self-hosted `libretranslate`).
- **Studio quality (paid APIs)**: Set `OPENAI_API_KEY`, `ELEVENLABS_API_KEY` (or `AZURE_SPEECH_KEY` + `AZURE_SPEECH_REGION`), and `HUGGINGFACE_TOKEN` for `pyannote.audio`.

### 3. Run Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# Optional AI providers:
# pip install faster-whisper edge-tts
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 4. Run Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

## Production Deployment (Docker Compose)

```bash
cp .env.example .env
# Edit .env with strong SECRET_KEY, PostgreSQL password, S3/R2 & AI provider keys
docker compose up --build -d
```

## Running Tests

```bash
cd backend
pytest -v
```
