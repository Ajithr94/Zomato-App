"""Run the web version (the API plus the page in public/) on this computer.

Example: .venv\\Scripts\\python.exe scripts\\serve_web.py
Then open http://127.0.0.1:8000

On Vercel the page in public/ is served by the CDN and the API by main.py, so this script is
only for local use. It reads GROQ_API_KEY from .env like the Streamlit app does.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from main import app  # noqa: E402


def build_app():
    """The API app with public/ served at /. Routes under /api are matched first."""
    app.mount("/", StaticFiles(directory=ROOT / "public", html=True), name="public")
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the Bangalore Bites web version locally.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    print(f"Bangalore Bites web version: http://{args.host}:{args.port}")
    uvicorn.run(build_app(), host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
