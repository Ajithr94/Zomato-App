r"""Entrypoint for Vercel, which looks for an `app` object in main.py.

Locally, run the web version with: .venv\Scripts\python.exe scripts\serve_web.py
"""

from src.api.server import app  # noqa: F401
