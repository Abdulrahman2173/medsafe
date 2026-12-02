from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"  # development | test | production
    database_url: str = "sqlite:///./medsafe_dev.db"
    redis_url: str = ""  # optional; empty = in-process fallback
    # No default secret: must be provided (tests set one explicitly).
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = 120
    auth_rate_limit_per_minute: int = 10
    cors_origins: str = ""  # comma-separated
    ocr_languages: str = "eng"  # add "ara" once the Arabic tesseract data is installed
    ocr_min_confidence: float = 0.55
    match_min_confidence: float = 0.70
    upload_max_bytes: int = 8 * 1024 * 1024
    report_share_hours: int = 72
    public_base_url: str = "http://localhost:8000"
    emergency_guidance: str = "Call your local emergency number immediately."
    # Drug data source configuration (see docs/medical-safety)
    interaction_source_name: str = ""
    interaction_api_url: str = ""
    interaction_api_key: str = ""
    llm_api_key: str = ""
    # Optional AI image reader (fallback beside Tesseract). Off by default; key comes from env only.
    vision_enabled: bool = False
    gemini_api_key: str = ""
    report_ai_enabled: bool = False  # medical-report extraction; off by default
    safety_ai_enabled: bool = False  # AI second look in the medication safety check; off by default
    vision_model: str = "gemini-3.5-flash-lite"
    vision_timeout_s: float = 20.0
    vision_daily_limit: int = 200

    @property
    def is_prod(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if not s.jwt_secret:
        if s.is_prod:
            raise RuntimeError("JWT_SECRET must be set in production")
        # dev convenience: random per-process secret (tokens die on restart)
        import secrets
        object.__setattr__(s, "jwt_secret", secrets.token_urlsafe(48))
    if s.is_prod and len(s.jwt_secret) < 32:
        raise RuntimeError("JWT_SECRET too short")
    return s
