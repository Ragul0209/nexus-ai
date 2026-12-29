"""Ask the configured language model. The rest of the app uses only this file."""

from pydantic import BaseModel

from app.core.config import LLMProvider, settings


class LanguageModelError(Exception):
    """No answer from the model. The message is safe to show to users."""


class GeneratedAnswer(BaseModel):
    """The form the model must fill in."""

    answered: bool  # False if the passages do not contain the answer
    quotes: list[str]  # before the answer, so that it looks for evidence first
    answer: str


def generate_answer(instructions: str, prompt: str) -> GeneratedAnswer:
    """Uses only the provider in the settings, and never another one instead.

    Switching to Gemini when Ollama is off would send private text to Google
    without anyone noticing.
    """
    # Imported here, because both files import the classes above.
    from app.llm import gemini, ollama

    if settings.LLM_PROVIDER == LLMProvider.GEMINI:
        return gemini.generate_answer(instructions, prompt)
    return ollama.generate_answer(instructions, prompt)
