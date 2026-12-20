import warnings
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"  # backend/.env


class Settings(BaseSettings):
    DATABASE_URL: str
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    ENVIRONMENT: str = "development"  # set to "production" when deployed
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"  # comma separated
    RATE_LIMIT_ENABLED: bool = True

    model_config = SettingsConfigDict(env_file=ENV_FILE)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @model_validator(mode="after")
    def check_secret(self):
        weak = len(self.JWT_SECRET) < 32 or self.JWT_SECRET.startswith("change-me")
        if weak and self.ENVIRONMENT == "production":
            raise ValueError("JWT_SECRET is too weak for production (32+ random characters needed)")
        if len(self.JWT_SECRET) < 32:
            warnings.warn("JWT_SECRET is shorter than 32 characters: use a longer random value")
        return self


settings = Settings()