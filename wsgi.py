"""WSGI entry point for PythonAnywhere (and any WSGI host).

PythonAnywhere's standard web apps speak WSGI; FastAPI is ASGI. a2wsgi
bridges the two for ordinary request/response traffic (this API uses no
WebSockets). On PythonAnywhere:
  1. Create a Manual configuration web app.
  2. Point the WSGI file at this module's `application`.
  3. `pip install --user a2wsgi` in a Bash console.

For the ASGI beta (or any ASGI server), use `uvicorn app.main:app` instead
— see DEPLOYMENT.md.
"""

from __future__ import annotations

from a2wsgi import WSGIMiddleware

from app.main import app

application = WSGIMiddleware(app)
