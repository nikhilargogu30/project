"""Application package for the simple message search API.

This package contains the FastAPI application, models, and utility
functions required to implement a search endpoint over the messages
provided by the November 7 API.
"""

from .main import app  # noqa: F401  # re-export for `uvicorn app:app`