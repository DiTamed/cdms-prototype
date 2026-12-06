from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "CDMS"
    database_url: str = "postgresql+psycopg2://cdms:cdms@localhost:5432/cdms"
    inventory_base_url: str = "http://inventory:8001"
    poll_interval_seconds: int = 300
    inventory_page_size: int = 100
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
