"""Process entry. Run it with `uvicorn --factory skadi.main:build`."""

from fastapi import FastAPI

from skadi.app import create_app
from skadi.config import load_settings, validate_settings
from skadi.logging import configure_logging


def build() -> FastAPI:
    """Validate the environment and return the application."""
    configure_logging()
    settings = load_settings()
    validate_settings(settings)
    return create_app(settings)
