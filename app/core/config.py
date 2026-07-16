from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "EAD Internship API"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True

settings = Settings()
