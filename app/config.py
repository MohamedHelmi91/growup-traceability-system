from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Grow Up Traceability Platform"
    database_url: str = "sqlite:///./growup.db"
    secret_key: str = "change-me"
    mqtt_enabled: bool = False
    mqtt_broker: str = "localhost"
    mqtt_port: int = 1883
    mqtt_topic: str = "growup/+/+/telemetry"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
