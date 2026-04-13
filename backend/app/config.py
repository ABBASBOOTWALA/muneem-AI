from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "Daily Business Report Generator"
    app_env: str = "development"
    debug: bool = True
    secret_key: SecretStr = SecretStr("change-me-to-a-random-secret-key")
    api_v1_prefix: str = "/api/v1"

    # Database
    database_url: str = "sqlite+aiosqlite:///./dev.db"

    # Claude AI
    anthropic_api_key: SecretStr = SecretStr("")

    # Google Sheets OAuth
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    google_redirect_uri: str = "http://localhost:8000/api/v1/integrations/google/callback"

    # SendGrid Email
    sendgrid_api_key: SecretStr = SecretStr("")
    sendgrid_from_email: str = "reports@yourdomain.com"
    sendgrid_from_name: str = "Business Report Generator"

    # Twilio (WhatsApp + SMS)
    twilio_account_sid: str = ""
    twilio_auth_token: SecretStr = SecretStr("")
    twilio_whatsapp_from: str = "whatsapp:+14155238886"
    twilio_sms_from: str = ""

    # Slack
    slack_webhook_url: str = ""

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Frontend URL (for CORS)
    frontend_url: str = "http://localhost:5173"

    # JWT
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7
    jwt_algorithm: str = "HS256"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"


settings = Settings()
