"""Entry point for the simple message search API.

This module instantiates a FastAPI application with a single `/search`
endpoint.  It downloads the messages from the November 7 API at
start‑up and stores them in memory for fast querying.  Clients can
specify a query string and optional pagination parameters to retrieve
messages matching the query.

Example usage:

    uvicorn app.main:app --reload
"""

from __future__ import annotations

import asyncio
import os
from typing import List

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse

from .models import Message, SearchResponse

app = FastAPI(title="Simple Message Search API")

# Base URL of the upstream API.  Can be overridden via environment variable.
NOVEMBER7_API_URL = os.getenv(
    "NOVEMBER7_API_URL",
    "https://november7-730026606190.europe-west1.run.app/messages",
)

# In‑memory cache of messages.  Populated on first use or at startup.
_messages_cache: List[Message] = []

async def fetch_messages() -> None:
    """Fetch all messages from the upstream API and populate the cache.

    The upstream `/messages` endpoint returns paginated data with a `skip`
    and `limit` parameter.  The default `limit` is 100 messages per page【393854398029744†L18-L26】.
    To retrieve the entire data set we repeatedly request pages until no
    more items are returned.  The resulting messages are stored as
    `Message` objects in the global `_messages_cache`.

    This function is idempotent; if the cache is already populated it
    returns immediately.
    """

    global _messages_cache
    # Skip fetching if we already have messages loaded
    if _messages_cache:
        return

    messages: List[Message] = []
    skip = 0
    limit = 200  # fetch 200 messages per request to reduce round trips
    async with httpx.AsyncClient(timeout=15.0) as client:
        while True:
            params = {"skip": skip, "limit": limit}
            try:
                resp = await client.get(NOVEMBER7_API_URL, params=params)
                resp.raise_for_status()
            except Exception as exc:
                # Clear partial results on failure to avoid inconsistent state
                _messages_cache = []
                raise HTTPException(status_code=502, detail=f"Failed to fetch messages: {exc}")
            data = resp.json()
            items = data.get("items", [])
            # Convert each item into a Message object.  Use list comprehension
            for item in items:
                try:
                    messages.append(Message(**item))
                except Exception:
                    # Skip malformed messages silently
                    continue
            # Break if we received fewer than `limit` items; no more pages
            if len(items) < limit:
                break
            skip += limit
    _messages_cache = messages


async def get_messages() -> List[Message]:
    """Return the cached list of messages, fetching them if necessary."""
    # Trigger loading on first access
    await fetch_messages()
    return _messages_cache


@app.on_event("startup")
async def on_startup() -> None:
    """Background task executed when the application starts.

    We initiate fetching of messages but do not await it to avoid blocking
    the event loop.  Instead, fetching will complete in the background
    while the service is ready to accept incoming requests.  The first
    search request will await the result if it has not finished yet.
    """
    # Start background task to fetch messages; store the task to prevent GC
    loop = asyncio.get_event_loop()
    loop.create_task(fetch_messages())


@app.get("/search", response_model=SearchResponse, summary="Search messages")
async def search(
    q: str = Query(..., min_length=1, description="Search term (case‑insensitive)"),
    page: int = Query(1, ge=1, description="Page number (1‑based)"),
    page_size: int = Query(10, ge=1, le=100, description="Number of results per page (max 100)"),
) -> SearchResponse:
    """Search the cached messages for the query string.

    The search is case‑insensitive and matches the substring within the
    message text or the user name.  Results are paginated according to
    the `page` and `page_size` parameters.
    """
    messages = await get_messages()
    query = q.lower()
    # Filter messages by presence of the query in the message or user name
    matched: List[Message] = [
        m for m in messages if query in m.message.lower() or query in m.user_name.lower()
    ]
    total = len(matched)
    # Calculate slice indices for pagination
    start = (page - 1) * page_size
    end = start + page_size
    page_items = matched[start:end]
    return SearchResponse(
        total=total, page=page, page_size=page_size, items=page_items
    )