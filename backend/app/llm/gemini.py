"""The only place that talks to Google Gemini."""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import TYPE_CHECKING

from pydantic import BaseModel, ValidationError

from app.core.config import settings

if TYPE_CHECKING:
    from google.genai import Client

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 30
ATTEMPTS = 2  # try once more after a short problem
MAX_OUTPUT_TOKENS = 8192  # includes the model's hidden thinking


class GeminiError(Exception):
    """No answer from Gemini. The message is safe to show to users."""


class GeneratedAnswer(BaseModel):
    """The form Gemini must fill in."""

    answered: bool  # False if the passages do not contain the answer
    answer: str


def generate_answer(instructions: str, prompt: str) -> GeneratedAnswer:
    """Send the prompt to Google. It leaves this computer!"""
    if not (settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.get_secret_value()):
        raise GeminiError("AI answers are not set up: GEMINI_API_KEY is missing")

    from google.genai import errors, types

    try:
        response = _client().models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=instructions,
                response_mime_type="application/json",
                response_schema=GeneratedAnswer,
                max_output_tokens=MAX_OUTPUT_TOKENS,
            ),
        )
    except errors.APIError as error:
        logger.error("Gemini refused the request: %s", error)
        raise GeminiError(_explain(error.code)) from error
    except Exception as error:
        # No internet, too slow, ... The library does not document these types.
        logger.exception("Could not reach Gemini")
        raise GeminiError("Gemini could not be reached. Try again later") from error

    try:
        return GeneratedAnswer.model_validate_json(response.text or "")
    except ValidationError as error:
        # For example blocked by a safety filter, or cut off in the middle.
        reasons = [str(item.finish_reason) for item in response.candidates or []]
        logger.error("Gemini gave no usable answer: %s", reasons)
        raise GeminiError("Gemini gave no usable answer. Try again") from error


def _explain(code: int) -> str:
    if code == 429:
        return "The Gemini limit is reached. Wait a little and try again"
    if code in (400, 401, 402, 403, 404):
        return "Gemini refused the request. Check the API key, billing and model name"
    return "Gemini is having problems. Try again later"


@lru_cache(maxsize=1)
def _client() -> Client:
    from google.genai import Client, types  # slow, so only when needed

    return Client(
        api_key=settings.GEMINI_API_KEY.get_secret_value(),
        http_options=types.HttpOptions(
            timeout=TIMEOUT_SECONDS * 1000,  # milliseconds
            retry_options=types.HttpRetryOptions(attempts=ATTEMPTS),
        ),
    )
