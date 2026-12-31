"""Serve the Vite build and API together without a temporary production database."""

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if not (dist / "index.html").is_file():
    raise RuntimeError("Build the frontend before starting the hosted service.")

url = os.environ.get("DATABASE_URL", "").strip()
configured = url not in ("", "PENDING_NEON_URL")
if configured:
    if not url.startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
        raise RuntimeError("DATABASE_URL must be a PostgreSQL connection string.")
    os.environ["DATABASE_URL"] = url
    from main import app

else:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/", response_class=HTMLResponse)
    def setup():
        return """<!doctype html><html lang="en"><head><meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>StockFlow · Setup</title><style>
        body{margin:0;background:#102e34;color:#f5f7f8;font:17px/1.6 system-ui;
        min-height:100vh;display:grid;place-items:center}
        main{width:min(85%,32rem)}b{color:#58e6c6;font-size:1.4rem}
        h1{letter-spacing:-.04em;line-height:1.12}p{color:#c3d9d9}
        </style></head><body><main><b>≋ StockFlow</b><h1>Inventory setup in progress</h1>
        <p>Sign-in and inventory updates will be available once the database is connected.</p>
        </main></body></html>"""


@app.get("/healthz", include_in_schema=False)
def health():
    return {"status": "ready" if configured else "setup"}


if configured:
    app.mount("/", StaticFiles(directory=dist, html=True), name="dashboard")
