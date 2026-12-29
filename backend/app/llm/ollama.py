"""Talks to Ollama, which runs a language model on this computer."""

import logging

import httpx
from pydantic import ValidationError

from app.core.config import settings
from app.llm.generator import GeneratedAnswer, LanguageModelError

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 300  # a laptop without a graphics card is slow
# Tokens for the prompt and the answer together. Ollama's own default of 4096
# is too close to the size of our prompt, and it cuts off what does not fit.
CONTEXT_TOKENS = 8192
MAX_ANSWER_TOKENS = 800


def generate_answer(instructions: str, prompt: str) -> GeneratedAnswer:
    try:
        response = httpx.post(
            f"{settings.OLLAMA_URL}/api/chat",
            json={
                "model": settings.OLLAMA_MODEL,
                "messages": [
                    {"role": "system", "content": instructions},
                    {"role": "user", "content": prompt},
                ],
                "format": GeneratedAnswer.model_json_schema(),
                "stream": False,
                "think": False,  # hidden thinking would take minutes here
                "options": {
                    "temperature": 0,  # facts, not creativity
                    "num_ctx": CONTEXT_TOKENS,
                    "num_predict": MAX_ANSWER_TOKENS,
                },
            },
            timeout=httpx.Timeout(TIMEOUT_SECONDS, connect=5),
            trust_env=False,  # never through a proxy: the text stays here
        )
        response.raise_for_status()
        return GeneratedAnswer.model_validate_json(
            response.json()["message"]["content"]
        )
    except httpx.ConnectError as error:
        raise LanguageModelError(
            "Ollama is not running. Start the Ollama app and try again"
        ) from error
    except httpx.TimeoutException as error:
        logger.error("Ollama took longer than %s seconds", TIMEOUT_SECONDS)
        raise LanguageModelError("The AI model took too long. Try again") from error
    except httpx.HTTPStatusError as error:
        logger.error("Ollama refused the request: %s", error.response.text)
        if error.response.status_code == 404:
            message = f"The AI model is missing. Run: ollama pull {settings.OLLAMA_MODEL}"
        else:
            message = "The AI model is having problems. Try again later"
        raise LanguageModelError(message) from error
    except (httpx.HTTPError, ValidationError, ValueError, KeyError) as error:
        # For example an answer that was cut off in the middle.
        logger.exception("Ollama gave no usable answer")
        raise LanguageModelError("The AI model gave no usable answer. Try again") from error
