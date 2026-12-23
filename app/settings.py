from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "aiops-api"
    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str = "sqlite:///./aiops.db"
    ollama_base_url: str = "http://ollama:11434"
    ollama_model: str = "qwen3:4b"
    prometheus_url: str = "http://prometheus:9090"
    loki_url: str = "http://loki:3100"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
