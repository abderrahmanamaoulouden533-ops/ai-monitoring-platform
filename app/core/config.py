"""Typed application settings loaded from environment / .env file."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "AI Monitoring Platform"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"

    # API
    api_v1_prefix: str = "/api/v1"

    # Database
    database_url: str = "sqlite:///./monitoring.db"

    # Security
    jwt_secret_key: str = "change-me-generate-a-strong-value"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    # Default seed credentials (used only by scripts/seed.py)
    default_admin_username: str = "admin"
    default_admin_password: str = "admin-change-me"
    default_viewer_username: str = "viewer"
    default_viewer_password: str = "viewer-change-me"

    # Collector
    collector_enabled: bool = True
    collector_interval_seconds: int = 15
    collector_timeout_seconds: float = 3.0

    # Alert thresholds
    alert_error_rate_threshold: float = 0.05
    alert_latency_avg_ms_threshold: float = 20.0
    alert_latency_p95_ms_threshold: float = 40.0

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = 120
    rate_limit_window_seconds: int = 60

    # Performance
    slow_request_threshold_ms: float = 500.0


settings = Settings()
