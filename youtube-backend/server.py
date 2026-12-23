"""ChordSathi YouTube Backend (FastAPI + yt-dlp + ffmpeg).

Accepts a YouTube URL, extracts audio safely into a temporary directory,
runs chord/key/BPM analysis via analyzer.py, and returns timestamped chords.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from collections import OrderedDict
from typing import Any
from urllib.parse import parse_qs, urlparse

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from analyzer import SR, analyze_audio

MAX_DURATION_SEC = int(os.getenv('MAX_DURATION_SEC', '900'))  # 15 minutes default
CACHE_SIZE = int(os.getenv('CACHE_SIZE', '64'))
ALLOWED_ORIGINS = [o.strip() for o in os.getenv('ALLOWED_ORIGINS', '*').split(',') if o.strip()]

app = FastAPI(title='ChordSathi YouTube Backend', version='1.0.0')
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS if ALLOWED_ORIGINS != ['*'] else ['*'],
    allow_credentials=False,
    allow_methods=['GET', 'POST', 'OPTIONS'],
    allow_headers=['*'],
)


@app.middleware('http')
async def add_private_network_header(request, call_next):
    response = await call_next(request)
    if request.headers.get('access-control-request-private-network') == 'true':
        response.headers['Access-Control-Allow-Private-Network'] = 'true'
    return response

_cache: OrderedDict[tuple[str, bool, int], dict[str, Any]] = OrderedDict()
_ID_RE = re.compile(r'^[a-zA-Z0-9_-]{11}$')


class AnalyzeRequest(BaseModel):
    url: str = Field(..., description='YouTube video URL or 11-character video ID')
    simple: bool = Field(False, description='Restrict chords to major/minor only')
    sensitivity: float = Field(0.5, ge=0.0, le=1.0, description='Chord change sensitivity (0..1)')


def extract_youtube_id(raw: str) -> str | None:
    s = (raw or '').strip()
    if _ID_RE.match(s):
        return s
    try:
        u = urlparse(s if re.match(r'^https?://', s, re.I) else f'https://{s}')
    except Exception:
        return None
    host = re.sub(r'^(www|m|music)\.', '', u.hostname or '', flags=re.I).lower()
    vid = ''
    if host == 'youtu.be':
        parts = [p for p in u.path.split('/') if p]
        vid = parts[0] if parts else ''
    elif host in {'youtube.com', 'youtube-nocookie.com'}:
        if u.path == '/watch':
            vid = (parse_qs(u.query).get('v') or [''])[0]
        else:
            m = re.match(r'^/(?:embed|shorts|live|v)/([a-zA-Z0-9_-]{11})', u.path)
            if m:
                vid = m.group(1)
    return vid if _ID_RE.match(vid) else None


def _run_cmd(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
    )


def _fetch_and_decode_youtube(video_id: str) -> tuple[str, np.ndarray]:
    yt_dlp = shutil.which('yt-dlp')
    ffmpeg = shutil.which('ffmpeg')
    if not yt_dlp or not ffmpeg:
        missing = [name for name, path in (('yt-dlp', yt_dlp), ('ffmpeg', ffmpeg)) if not path]
        raise HTTPException(status_code=503, detail=f"Missing server dependency: {', '.join(missing)}")

    url = f'https://www.youtube.com/watch?v={video_id}'
    meta_proc = _run_cmd([yt_dlp, '--no-playlist', '--dump-single-json', '--no-warnings', url], timeout=45)
    if meta_proc.returncode != 0:
        err = meta_proc.stderr.decode('utf-8', 'ignore').strip().splitlines()
        raise HTTPException(status_code=400, detail=err[-1] if err else 'Could not fetch video metadata from YouTube.')
    meta = json.loads(meta_proc.stdout.decode('utf-8', 'ignore'))
    title = str(meta.get('title') or f'YouTube video ({video_id})')
    duration = float(meta.get('duration') or 0)
    if meta.get('is_live'):
        raise HTTPException(status_code=400, detail='Live streams cannot be pre-analyzed. Use ChordSathi Live mode instead.')
    if duration > MAX_DURATION_SEC:
        raise HTTPException(
            status_code=400,
            detail=f'Video is longer than {MAX_DURATION_SEC // 60} minutes limit ({int(duration // 60)} min).',
        )

    with tempfile.TemporaryDirectory(prefix='chordsathi_') as tmp:
        out_tpl = os.path.join(tmp, 'audio.%(ext)s')
        dl_proc = _run_cmd([
            yt_dlp,
            '--no-playlist',
            '--no-warnings',
            '-f', 'bestaudio[ext=m4a]/bestaudio/best',
            '-o', out_tpl,
            url,
        ], timeout=120)
        if dl_proc.returncode != 0:
            err = dl_proc.stderr.decode('utf-8', 'ignore').strip().splitlines()
            raise HTTPException(status_code=502, detail=err[-1] if err else 'Failed to download audio stream.')

        files = [os.path.join(tmp, f) for f in os.listdir(tmp) if f.startswith('audio.')]
        if not files:
            raise HTTPException(status_code=502, detail='Audio download produced no file.')
        src_path = files[0]

        ff_proc = _run_cmd([
            ffmpeg,
            '-v', 'error',
            '-i', src_path,
            '-ac', '1',
            '-ar', str(SR),
            '-f', 'f32le',
            '-',
        ], timeout=90)
        if ff_proc.returncode != 0:
            err = ff_proc.stderr.decode('utf-8', 'ignore').strip().splitlines()
            raise HTTPException(status_code=500, detail=err[-1] if err else 'ffmpeg failed to decode audio.')

        samples = np.frombuffer(ff_proc.stdout, dtype=np.float32).copy()
        if samples.size == 0:
            raise HTTPException(status_code=500, detail='Decoded audio is empty.')
        return title, samples


@app.get('/')
def root() -> dict[str, str]:
    return {
        'service': 'ChordSathi YouTube Backend',
        'health': '/health',
        'analyze': 'POST /analyze {url, simple, sensitivity}',
    }


@app.get('/health')
def health() -> dict[str, Any]:
    return {
        'ok': True,
        'yt_dlp': bool(shutil.which('yt-dlp')),
        'ffmpeg': bool(shutil.which('ffmpeg')),
        'cached': len(_cache),
    }


@app.post('/analyze')
def analyze(req: AnalyzeRequest) -> dict[str, Any]:
    video_id = extract_youtube_id(req.url)
    if not video_id:
        raise HTTPException(status_code=400, detail='Invalid YouTube URL or video ID.')

    cache_key = (video_id, req.simple, round(req.sensitivity * 10))
    if cache_key in _cache:
        _cache.move_to_end(cache_key)
        return _cache[cache_key]

    title, samples = _fetch_and_decode_youtube(video_id)
    result = analyze_audio(samples, sr=SR, simple=req.simple, sensitivity=req.sensitivity)
    payload = {
        'id': video_id,
        'title': title,
        'url': f'https://www.youtube.com/watch?v={video_id}',
        **result,
    }
    _cache[cache_key] = payload
    while len(_cache) > CACHE_SIZE:
        _cache.popitem(last=False)
    return payload
