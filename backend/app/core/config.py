from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# config.py is at backend/app/core/, so parents[2] is backend/.
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):

    APP_NAME: str = "NEXUS AI"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    DATABASE_URL: str

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        extra="ignore"
    )


settings = Settings()
