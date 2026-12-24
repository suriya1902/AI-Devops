from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "aiops-api"
    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str = "sqlite:///./aiops.db"
    jwt_secret: str = "local-development-only-change-this-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    allow_registration: bool = False
    ollama_base_url: str = "http://ollama:11434"
    ollama_model: str = "qwen3:4b"
    prometheus_url: str = "http://prometheus:9090"
    loki_url: str = "http://loki:3100"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_production_secret(self):
        if self.app_env.lower() == "production" and (
            self.jwt_secret == "local-development-only-change-this-secret"
            or len(self.jwt_secret) < 32
        ):
            raise ValueError("Production requires a custom JWT_SECRET of at least 32 characters")
        return self


settings = Settings()
