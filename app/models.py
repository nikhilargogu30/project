"""Pydantic models for the message search service.

These models mirror the schema defined in the November 7 OpenAPI
specification for messages【393854398029744†L32-L36】 and define the shape
of the search response returned by our API.
"""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import List


class Message(BaseModel):
    """A single chat message.

    Attributes mirror the upstream `Message` schema: an identifier,
    the sender's user ID and name, a timestamp, and the text of the
    message itself【393854398029744†L32-L36】.
    """

    id: str = Field(..., description="Unique identifier for the message")
    user_id: str = Field(..., description="Unique identifier for the user")
    user_name: str = Field(..., description="Human‑readable name of the user")
    timestamp: str = Field(..., description="ISO‑8601 timestamp when the message was sent")
    message: str = Field(..., description="Content of the message")


class SearchResponse(BaseModel):
    """The response returned by the `/search` endpoint.

    It contains metadata about the search along with a list of matching
    messages.
    """

    total: int = Field(..., description="Total number of matching messages")
    page: int = Field(..., description="Current page number (1‑based)")
    page_size: int = Field(..., description="Number of messages per page")
    items: List[Message] = Field(..., description="List of messages on this page")