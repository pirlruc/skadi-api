"""Process entry. Run it with `uvicorn --factory skadi.main:build`."""

from fastapi import FastAPI

from skadi.app import create_app
from skadi.logging import configure_logging
from skadi.settings import load_settings, validate_settings


def build() -> FastAPI:
    """Validate the environment and return the application."""
    settings = load_settings()
    validate_settings(settings)
    configure_logging()
    return create_app(settings)
