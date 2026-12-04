from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    shop_name: str = "emall"
    emall_base_url: str = "https://emall.by"
    emall_search_path: str = "/search"
    user_agent: str = "ShopIntelligence/1.0"
    request_timeout: int = 30
    request_retries: int = 3
    database_url: str = "sqlite:///C:/Users/Администратор/new_projects/ShopIntelligence/shop_intelligence.db"
    log_level: str = "INFO"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cache_ttl_seconds: int = 300

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
    }


@lru_cache
def get_settings() -> Settings:
    return Settings()
