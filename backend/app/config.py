from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://adu:adu_dev_password@localhost:5432/adu_mapping"
    database_url_sync: str = "postgresql://adu:adu_dev_password@localhost:5432/adu_mapping"
    redis_url: str = "redis://localhost:6379/0"

    regrid_api_key: str = ""
    mapbox_access_token: str = ""
    skip_trace_api_key: str = ""

    backend_cors_origins: list[str] = ["http://localhost:3000", "http://localhost:3001"]
    environment: str = "development"

    storage_dir: str = "storage"

    model_config = {"env_file": "../.env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
