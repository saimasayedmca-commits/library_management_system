"""WSGI entrypoint for Render / Gunicorn and local web execution.

Production (Render):  gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60
Local web server:     python wsgi.py
"""
import os

from webapp import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("LMS_ENV", "").strip().lower() != "production"
    app.run(host="0.0.0.0", port=port, debug=debug)
