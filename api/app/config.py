from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://gst@localhost:5440/gst_dev"
    web_origin: str = "http://localhost:5173"

    gemini_api_key: str = ""  # empty means: only the saved sample answers work
    gemini_model: str = "gemini-3.5-flash-lite"

    daily_upload_limit: int = 20
    person_upload_limit: int = 3  # for one person on one day
    person_retry_limit: int = 3
    client_ip_header: str = ""  # behind a host's proxy: the header it puts the visitor's address in


settings = Settings()
