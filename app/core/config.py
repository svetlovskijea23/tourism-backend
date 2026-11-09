from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Tourism Crowdsourcing API"
    api_v1_prefix: str = "/api/v1"

    # MongoDB (строка подключения из MongoDB Atlas)
    mongo_url: str
    mongo_db: str = "tourism"
    # DNS-серверы для разрешения mongodb+srv:// (через запятую). Пусто = системные.
    # Помогает, если DNS провайдера не отвечает на SRV/TXT-запросы.
    dns_servers: str = ""

    # JWT
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440  # 24 часа

    # CORS: строка с адресами через запятую
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # Файлы
    upload_dir: str = "static/uploads"
    max_upload_size_mb: int = 5
    max_photos_per_poi: int = 10

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
