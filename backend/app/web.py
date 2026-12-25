"""Single-origin HTTP entry point for the compiled React client and FastAPI."""

from pathlib import Path

from fastapi.staticfiles import StaticFiles

from .main import app

frontend = Path(__file__).resolve().parents[2] / 'dist'
if not (frontend / 'index.html').is_file():
    raise RuntimeError('Frontend not built. Run npm ci and npm run build in the project root.')

# Keep all registered API routes ahead of the catch-all static mount.
app.mount('/', StaticFiles(directory=frontend, html=True), name='frontend')
