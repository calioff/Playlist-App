#!/usr/bin/env python3
import os
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import yt_dlp
import re

app = Flask(__name__, static_folder="static", static_url_path="")
CORS(app)

def parse_duration(seconds):
    if not seconds:
        return "—"
    seconds = int(seconds)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"

def normalize_url(raw):
    raw = raw.strip()
    if raw.startswith("http"):
        return raw
    if re.match(r'^PL[A-Za-z0-9_-]+$', raw):
        return f"https://www.youtube.com/playlist?list={raw}"
    if re.match(r'^[A-Za-z0-9_-]{11}$', raw):
        return f"https://www.youtube.com/watch?v={raw}"
    return raw

def thumb(vid_id):
    return f"https://img.youtube.com/vi/{vid_id}/mqdefault.jpg"

def fmt_date(d):
    if d and len(d) == 8:
        return f"{d[:4]}-{d[4:6]}-{d[6:]}"
    return d or ""

@app.route("/")
def index():
    return send_from_directory("static", "index.html")

@app.route("/health")
def health():
    import yt_dlp as _ydl
    return jsonify({"status": "ok", "yt_dlp_version": _ydl.version.__version__})

@app.route("/playlist")
def get_playlist():
    url = request.args.get("url", "").strip()
    if not url:
        return jsonify({"error": "Falta el parámetro 'url'"}), 400

    url = normalize_url(url)

    # Options that work better on cloud / avoid bot detection
    ydl_opts = {
        "quiet": True,
        "extract_flat": "in_playlist",
        "skip_download": True,
        "ignoreerrors": True,
        "no_warnings": True,
        "playlistend": 100,
        # Rotate user agents to avoid blocks
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        },
        # Use the android client which is less restricted
        "extractor_args": {
            "youtube": {
                "player_client": ["android", "web"],
            }
        },
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

        if not info:
            return jsonify({"error": "No se encontró contenido. Comprueba que la playlist sea pública."}), 404

        # Single video
        if info.get("_type") != "playlist":
            vid_id = info.get("id", "")
            return jsonify({
                "title": info.get("title", "Vídeo"),
                "channel": info.get("uploader") or info.get("channel", ""),
                "trackCount": 1,
                "tracks": [{
                    "id": vid_id,
                    "title": info.get("title", "Sin título"),
                    "channel": info.get("uploader") or info.get("channel", ""),
                    "duration": info.get("duration", 0) or 0,
                    "durationFmt": parse_duration(info.get("duration")),
                    "publishedAt": fmt_date(info.get("upload_date", "")),
                    "thumbnail": thumb(vid_id),
                    "description": (info.get("description") or "")[:200],
                    "url": f"https://www.youtube.com/watch?v={vid_id}",
                }]
            })

        # Playlist
        entries = [e for e in (info.get("entries") or []) if e]
        if not entries:
            return jsonify({"error": "La playlist está vacía o es privada."}), 404

        tracks = []
        for entry in entries:
            vid_id = entry.get("id") or ""
            duration = entry.get("duration", 0) or 0
            tracks.append({
                "id": vid_id,
                "title": entry.get("title", "Sin título"),
                "channel": (
                    entry.get("uploader")
                    or entry.get("channel")
                    or info.get("uploader")
                    or info.get("channel", "")
                ),
                "duration": duration,
                "durationFmt": parse_duration(duration),
                "publishedAt": fmt_date(entry.get("upload_date", "")),
                "thumbnail": thumb(vid_id),
                "description": (entry.get("description") or "")[:200],
                "url": f"https://www.youtube.com/watch?v={vid_id}",
            })

        return jsonify({
            "title": info.get("title", "Playlist"),
            "channel": info.get("uploader") or info.get("channel", ""),
            "trackCount": len(tracks),
            "tracks": tracks,
        })

    except yt_dlp.utils.DownloadError as e:
        msg = str(e)
        if "private" in msg.lower() or "unavailable" in msg.lower():
            return jsonify({"error": "La playlist es privada o no existe."}), 404
        return jsonify({"error": f"yt-dlp no pudo acceder: {msg[:200]}"}), 500
    except Exception as e:
        return jsonify({"error": f"Error: {str(e)[:200]}"}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5555))
    app.run(host="0.0.0.0", port=port)
