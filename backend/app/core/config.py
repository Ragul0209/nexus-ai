from enum import StrEnum
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# config.py is at backend/app/core/, so parents[2] is backend/.
BACKEND_DIR = Path(__file__).resolve().parents[2]


class LLMProvider(StrEnum):
    OLLAMA = "ollama"  # on this computer
    GEMINI = "gemini"  # sends the question and passages to Google


class Settings(BaseSettings):

    APP_NAME: str = "NEXUS AI"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    DATABASE_URL: str

    # SecretStr hides the value if settings are ever printed or logged.
    JWT_SECRET_KEY: SecretStr = Field(min_length=32)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, gt=0)

    STORAGE_DIR: Path = BACKEND_DIR / "storage"
    MAX_UPLOAD_BYTES: int = Field(default=20 * 1024 * 1024, gt=0)

    # 127.0.0.1, because "localhost" can be slow to connect on Windows.
    QDRANT_URL: str = "http://127.0.0.1:6333"
    QDRANT_COLLECTION: str = "nexus_knowledge"
    INDEX_IN_BACKGROUND: bool = True  # the tests turn this off

    # Which language model writes the answers.
    LLM_PROVIDER: LLMProvider = LLMProvider.OLLAMA
    OLLAMA_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "qwen3.5:4b"
    # Only needed for Gemini.
    GEMINI_API_KEY: SecretStr | None = None
    GEMINI_MODEL: str = "gemini-3.8-flash"

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        extra="ignore"
    )


settings = Settings()
