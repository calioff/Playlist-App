# 🎧 Playlist de Audio — YouTube

Convierte listas de YouTube en tracklists de podcast. Exporta en JSON, M3U, RSS, CSV y texto plano.

## 🚀 Despliegue en Railway (gratis, 5 minutos)

### Paso 1 — Sube el código a GitHub

1. Ve a [github.com](https://github.com) e inicia sesión (o crea una cuenta gratis)
2. Haz clic en **"New repository"** (botón verde arriba a la derecha)
3. Ponle nombre: `yt-playlist-audio`
4. Deja todo por defecto y pulsa **"Create repository"**
5. En la página del repositorio vacío, haz clic en **"uploading an existing file"**
6. Arrastra todos los archivos de esta carpeta (incluida la subcarpeta `static/`)
7. Pulsa **"Commit changes"**

### Paso 2 — Despliega en Railway

1. Ve a [railway.app](https://railway.app) e inicia sesión con tu cuenta de GitHub
2. Haz clic en **"New Project"**
3. Selecciona **"Deploy from GitHub repo"**
4. Elige el repositorio `yt-playlist-audio`
5. Railway detecta automáticamente que es Python y lo despliega solo
6. En 2-3 minutos tendrás una URL pública tipo `yt-playlist-audio.up.railway.app`

### ¡Listo! 🎉

Abre esa URL en cualquier dispositivo y compártela con quien quieras.

---

## Estructura del proyecto

```
yt-playlist-app/
├── server.py          # Backend Flask + yt-dlp
├── requirements.txt   # Dependencias Python
├── Procfile           # Comando de arranque para Railway
├── railway.json       # Configuración de Railway
└── static/
    └── index.html     # Frontend (app web)
```

## Tecnologías

- **Backend**: Python · Flask · yt-dlp
- **Frontend**: HTML/CSS/JS puro (sin frameworks)
- **Despliegue**: Railway (gratis hasta 500h/mes)
