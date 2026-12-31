"""Ask the configured language model. The rest of the app uses only this file."""

from pydantic import BaseModel

from app.core.config import LLMProvider, settings


class LanguageModelError(Exception):
    """No answer from the model. The message is safe to show to users."""


class GeneratedAnswer(BaseModel):
    """The form the model must fill in for a question."""

    answered: bool  # False if the passages do not contain the answer
    quotes: list[str]  # before the answer, so that it looks for evidence first
    answer: str


class GeneratedQuestion(BaseModel):
    """A follow-up question that can be understood on its own."""

    question: str


class GeneratedCause(BaseModel):
    quotes: list[str]
    cause: str


class GeneratedStep(BaseModel):
    quote: str
    explanation: str


class GeneratedExplanation(BaseModel):
    """The form the model must fill in to explain code."""

    summary: str
    steps: list[GeneratedStep]
    result: str


class GeneratedTablePurpose(BaseModel):
    name: str
    purpose: str


class GeneratedSchemaDescription(BaseModel):
    """The form the model must fill in to describe a database."""

    summary: str
    tables: list[GeneratedTablePurpose]


class GeneratedDiagnosis(BaseModel):
    """The form the model must fill in for an error."""

    related: bool  # False if the passages have nothing to do with the error
    explanation: str
    possible_causes: list[GeneratedCause]
    steps: list[str]
    missing_information: list[str]


def generate[Form: BaseModel](
    instructions: str, prompt: str, form: type[Form]
) -> Form:
    """Let the model fill in the form.

    Uses only the provider in the settings, and never another one instead.

    Switching to Gemini when Ollama is off would send private text to Google
    without anyone noticing.
    """
    # Imported here, because both files import the classes above.
    from app.llm import gemini, ollama

    if settings.LLM_PROVIDER == LLMProvider.GEMINI:
        return gemini.generate(instructions, prompt, form)
    return ollama.generate(instructions, prompt, form)
