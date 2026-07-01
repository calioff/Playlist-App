#!/usr/bin/env python3
import os
from flask import Flask, jsonify, request, send_from_directory, Response
from flask_cors import CORS
import yt_dlp
import re
import requests as req

app = Flask(__name__, static_folder="static", static_url_path="")
CORS(app)

YDL_COMMON = {
    "quiet": True,
    "skip_download": True,
    "ignoreerrors": True,
    "no_warnings": True,
    "http_headers": {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    },
    "extractor_args": {
        "youtube": {"player_client": ["android", "web"]}
    },
}

def parse_duration(seconds):
    if not seconds: return "—"
    s = int(seconds)
    h, m, sec = s // 3600, (s % 3600) // 60, s % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"

def normalize_url(raw):
    raw = raw.strip()
    if raw.startswith("http"): return raw
    if re.match(r'^PL[A-Za-z0-9_-]+$', raw):
        return f"https://www.youtube.com/playlist?list={raw}"
    if re.match(r'^[A-Za-z0-9_-]{11}$', raw):
        return f"https://www.youtube.com/watch?v={raw}"
    return raw

def fmt_date(d):
    if d and len(d) == 8: return f"{d[:4]}-{d[4:6]}-{d[6:]}"
    return d or ""

def thumb(vid_id):
    return f"https://img.youtube.com/vi/{vid_id}/mqdefault.jpg"

@app.route("/")
def index():
    return send_from_directory("static", "index.html")

@app.route("/health")
def health():
    return jsonify({"status": "ok", "yt_dlp_version": yt_dlp.version.__version__})

@app.route("/playlist")
def get_playlist():
    url = request.args.get("url", "").strip()
    if not url: return jsonify({"error": "Falta 'url'"}), 400
    url = normalize_url(url)
    opts = {**YDL_COMMON, "extract_flat": "in_playlist", "playlistend": 100}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
        if not info:
            return jsonify({"error": "No se encontró contenido. ¿Es pública la playlist?"}), 404

        if info.get("_type") != "playlist":
            vid_id = info.get("id", "")
            return jsonify({
                "title": info.get("title", "Vídeo"),
                "channel": info.get("uploader") or info.get("channel", ""),
                "trackCount": 1,
                "tracks": [{"id": vid_id, "title": info.get("title", "Sin título"),
                    "channel": info.get("uploader") or info.get("channel", ""),
                    "duration": info.get("duration", 0) or 0,
                    "durationFmt": parse_duration(info.get("duration")),
                    "publishedAt": fmt_date(info.get("upload_date", "")),
                    "thumbnail": thumb(vid_id), "description": "",
                    "url": f"https://www.youtube.com/watch?v={vid_id}"}]
            })

        entries = [e for e in (info.get("entries") or []) if e]
        if not entries:
            return jsonify({"error": "Playlist vacía o privada."}), 404

        tracks = []
        for e in entries:
            vid_id = e.get("id") or ""
            dur = e.get("duration", 0) or 0
            tracks.append({
                "id": vid_id,
                "title": e.get("title", "Sin título"),
                "channel": e.get("uploader") or e.get("channel") or info.get("uploader") or "",
                "duration": dur, "durationFmt": parse_duration(dur),
                "publishedAt": fmt_date(e.get("upload_date", "")),
                "thumbnail": thumb(vid_id),
                "description": (e.get("description") or "")[:200],
                "url": f"https://www.youtube.com/watch?v={vid_id}",
            })
        return jsonify({
            "title": info.get("title", "Playlist"),
            "channel": info.get("uploader") or info.get("channel", ""),
            "trackCount": len(tracks), "tracks": tracks,
        })
    except Exception as e:
        return jsonify({"error": str(e)[:300]}), 500

@app.route("/audio-url")
def audio_url():
    vid_id = request.args.get("id", "").strip()
    if not re.match(r'^[A-Za-z0-9_-]{11}$', vid_id):
        return jsonify({"error": "ID de vídeo inválido"}), 400

    opts = {
        **YDL_COMMON,
        "format": "bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best",
        "extract_flat": False,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(
                f"https://www.youtube.com/watch?v={vid_id}", download=False
            )
        if not info:
            return jsonify({"error": "No se pudo obtener el audio"}), 404

        audio_url_val = info.get("url")
        if not audio_url_val:
            for f in reversed(info.get("formats", [])):
                if f.get("acodec") != "none" and f.get("vcodec") == "none":
                    audio_url_val = f.get("url")
                    break
            if not audio_url_val:
                for f in reversed(info.get("formats", [])):
                    if f.get("acodec") != "none":
                        audio_url_val = f.get("url")
                        break

        if not audio_url_val:
            return jsonify({"error": "No se encontró stream de audio"}), 404

        return jsonify({
            "url": audio_url_val,
            "title": info.get("title", ""),
            "duration": info.get("duration", 0),
            "ext": info.get("ext", ""),
        })
    except Exception as e:
        return jsonify({"error": str(e)[:300]}), 500

@app.route("/proxy-audio")
def proxy_audio():
    audio_src = request.args.get("src", "").strip()
    if not audio_src or not audio_src.startswith("http"):
        return jsonify({"error": "src inválido"}), 400

    headers = {
        "User-Agent": YDL_COMMON["http_headers"]["User-Agent"],
        "Referer": "https://www.youtube.com/",
        "Origin": "https://www.youtube.com",
    }
    range_header = request.headers.get("Range")
    if range_header:
        headers["Range"] = range_header

    try:
        upstream = req.get(audio_src, headers=headers, stream=True, timeout=15)
        resp_headers = {
            "Content-Type": upstream.headers.get("Content-Type", "audio/mp4"),
            "Accept-Ranges": "bytes",
            "Access-Control-Allow-Origin": "*",
        }
        if "Content-Range" in upstream.headers:
            resp_headers["Content-Range"] = upstream.headers["Content-Range"]
        if "Content-Length" in upstream.headers:
            resp_headers["Content-Length"] = upstream.headers["Content-Length"]

        return Response(
            upstream.iter_content(chunk_size=65536),
            status=upstream.status_code,
            headers=resp_headers,
        )
    except Exception as e:
        return jsonify({"error": str(e)[:200]}), 502

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5555))
    app.run(host="0.0.0.0", port=port)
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
