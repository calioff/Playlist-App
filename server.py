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

def normalize_url(url_or_id):
    url_or_id = url_or_id.strip()
    if url_or_id.startswith("http"):
        return url_or_id
    if re.match(r'^PL[A-Za-z0-9_-]+$', url_or_id):
        return f"https://www.youtube.com/playlist?list={url_or_id}"
    if re.match(r'^[A-Za-z0-9_-]{11}$', url_or_id):
        return f"https://www.youtube.com/watch?v={url_or_id}"
    return url_or_id

@app.route("/")
def index():
    return send_from_directory("static", "index.html")

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

@app.route("/playlist")
def get_playlist():
    url = request.args.get("url", "").strip()
    if not url:
        return jsonify({"error": "Falta el parámetro 'url'"}), 400

    url = normalize_url(url)

    ydl_opts = {
        "quiet": True,
        "extract_flat": "in_playlist",
        "skip_download": True,
        "ignoreerrors": True,
        "no_warnings": True,
        "playlistend": 100,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

        if not info:
            return jsonify({"error": "No se encontró contenido en esa URL"}), 404

        # Vídeo individual
        if info.get("_type") != "playlist":
            vid_id = info.get("id", "")
            track = {
                "id": vid_id,
                "title": info.get("title", "Sin título"),
                "channel": info.get("uploader") or info.get("channel", ""),
                "duration": info.get("duration", 0),
                "durationFmt": parse_duration(info.get("duration")),
                "publishedAt": info.get("upload_date", ""),
                "thumbnail": f"https://img.youtube.com/vi/{vid_id}/mqdefault.jpg",
                "description": (info.get("description") or "")[:200],
                "url": f"https://www.youtube.com/watch?v={vid_id}",
            }
            return jsonify({
                "title": info.get("title", "Vídeo"),
                "channel": track["channel"],
                "trackCount": 1,
                "tracks": [track],
            })

        # Playlist
        entries = info.get("entries") or []
        tracks = []
        for entry in entries:
            if not entry:
                continue
            vid_id = entry.get("id") or ""
            upload = entry.get("upload_date", "") or ""
            if len(upload) == 8:
                upload = f"{upload[:4]}-{upload[4:6]}-{upload[6:]}"
            duration = entry.get("duration", 0) or 0
            tracks.append({
                "id": vid_id,
                "title": entry.get("title", "Sin título"),
                "channel": entry.get("uploader") or entry.get("channel") or info.get("uploader", ""),
                "duration": duration,
                "durationFmt": parse_duration(duration),
                "publishedAt": upload,
                "thumbnail": f"https://img.youtube.com/vi/{vid_id}/mqdefault.jpg",
                "description": (entry.get("description") or "")[:200],
                "url": f"https://www.youtube.com/watch?v={vid_id}",
            })

        return jsonify({
            "title": info.get("title", "Playlist"),
            "channel": info.get("uploader") or info.get("channel", ""),
            "trackCount": len(tracks),
            "tracks": tracks,
        })

    except Exception as e:
        return jsonify({"error": str(e)[:300]}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5555))
    app.run(host="0.0.0.0", port=port)
