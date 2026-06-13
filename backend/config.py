from pydantic_settings import BaseSettings
from pathlib import Path
import os


class Settings(BaseSettings):
    anthropic_api_key: str = ""
    voyage_api_key: str = ""
    brave_api_key: str = ""
    github_token: str = ""
    secret_key: str = "changeme"
    chroma_path: str = "data/chroma"
    uploads_path: str = "data/uploads"

    model_config = {"env_file": ".env"}


settings = Settings()
