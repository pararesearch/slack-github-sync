import json
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Slack
    SLACK_BOT_TOKEN: str
    SLACK_SIGNING_SECRET: str
    SLACK_CHANNEL_ID: str

    # GitHub App
    GITHUB_APP_ID: int
    GITHUB_PRIVATE_KEY: str
    GITHUB_WEBHOOK_SECRET: str
    GITHUB_INSTALLATION_ID: int
    GITHUB_REPO_OWNER: str
    GITHUB_REPO_NAME: str

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/sync.db"

    # User mapping (JSON string: {"github_user": "SLACK_USER_ID"})
    USER_MAP: str = "{}"

    # Application
    LOG_LEVEL: str = "INFO"
    PORT: int = 3000

    @property
    def github_repo_full(self) -> str:
        return f"{self.GITHUB_REPO_OWNER}/{self.GITHUB_REPO_NAME}"

    @property
    def user_map_dict(self) -> dict[str, str]:
        return json.loads(self.USER_MAP)

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
