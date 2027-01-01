# ChordSathi YouTube Backend (`yt-dlp` + `ffmpeg` + FastAPI)

Chordify-style server for **ChordSathi**: send any YouTube link to `POST /analyze` and get the full song's **key, BPM, and timestamped chords** before you even press play. Works on **phones and desktops** with zero tab-sharing or microphone required!

> **Note:** Intended for personal/self-hosted use. Running a public `yt-dlp` service may violate YouTube's Terms of Service or trigger IP rate limits.

## Requirements
- Python 3.10+
- `ffmpeg` installed and on your `PATH`

## Run locally
```bash
cd youtube-backend
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn server:app --host 0.0.0.0 --port 8000
```

Check health:
```bash
curl http://localhost:8000/health
```

## Connect to ChordSathi
1. Open ChordSathi → **Live / YouTube** tab.
2. Paste a YouTube link and click **Load**.
3. Expand **Auto-analyze full song (optional server)**, paste `http://localhost:8000` (or your hosted URL), and click **Analyze full song**!

## Deploy with Docker (Render / Railway / Cloud Run / Fly.io)
```bash
docker build -t chordsathi-yt-backend .
docker run -p 8000:8000 chordsathi-yt-backend
```

Environment variables:
- `ALLOWED_ORIGINS` — comma-separated CORS origins (default `*`)
- `MAX_DURATION_SEC` — max video length in seconds (default `900`, i.e., 15 min)
- `CACHE_SIZE` — number of cached song results in memory (default `64`)
