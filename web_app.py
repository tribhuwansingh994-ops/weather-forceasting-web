"""WSGI alias module so both `gunicorn web_app:app` and `gunicorn app:app` work."""

from app import app, create_app

__all__ = ["app", "create_app"]
