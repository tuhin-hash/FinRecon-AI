from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[3] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "FinRecon AI"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    SECRET_KEY: str = "dev-only-insecure-secret-change-in-production-min-32-chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/finrecon_db"

    DATA_DIR: Path = Path("D:/FinRecon-AI/data")
    UPLOAD_DIR: Path = Path("D:/FinRecon-AI/data/raw")
    PROCESSED_DIR: Path = Path("D:/FinRecon-AI/data/processed")
    SYNTHETIC_DIR: Path = Path("D:/FinRecon-AI/data/synthetic")
    REPORT_DIR: Path = Path("D:/FinRecon-AI/data/reports")
    MODEL_DIR: Path = Path("D:/FinRecon-AI/data/models")

    MAX_UPLOAD_SIZE_MB: int = 25

    DEFAULT_AMOUNT_TOLERANCE: float = 0.05
    DEFAULT_DATE_TOLERANCE_DAYS: int = 3
    DEFAULT_FUZZY_THRESHOLD: float = 0.78

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2:3b"
    OLLAMA_TIMEOUT_SECONDS: int = 30

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    def ensure_directories(self) -> None:
        for path in (
            self.DATA_DIR,
            self.UPLOAD_DIR,
            self.PROCESSED_DIR,
            self.SYNTHETIC_DIR,
            self.REPORT_DIR,
            self.MODEL_DIR,
        ):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
