
import os
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

DEFAULT_SQLITE_PATH = os.path.join(
    BACKEND_DIR, "inventory_smvitm.db"
).replace("\\", "/")

DEFAULT_SQLITE_URL = f"sqlite:///{DEFAULT_SQLITE_PATH}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="allow",
    )

    SEED_DEMO_DATA: bool = False

    PROJECT_NAME: str = (
        "SMVITM AI-Powered Smart Inventory Management System"
    )
    PROJECT_SUBTITLE: str = (
        "AI-Powered Smart Inventory Management System for College Laboratories"
    )
    COLLEGE_NAME: str = (
        "Shri Madhwa Vadiraja Institute of Technology and Management (SMVITM)"
    )
    COLLEGE_LOCATION: str = "Bantakal, Udupi, Karnataka, India"
    DEPARTMENT: str = (
        "Department of Artificial Intelligence and Data Science"
    )

    # Use a new SECRET_KEY environment variable in production.
    SECRET_KEY: str = os.getenv(
        "SECRET_KEY",
        "local-development-only-change-before-production",
    )

    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    # BaseSettings reads DATABASE_URL from the environment.
    DATABASE_URL: str = DEFAULT_SQLITE_URL

    # Comma-separated origins, parsed by the property below.
    CORS_ORIGINS: str = (
        "http://localhost:5173,"
        "http://127.0.0.1:5173,"
        "http://localhost:3000"
    )

    @property
    def cors_origins(self) -> List[str]:
        return [
            origin.strip()
            for origin in self.CORS_ORIGINS.split(",")
            if origin.strip()
        ]

    UPLOAD_DIR: str = os.path.join(BACKEND_DIR, "uploads")

    # SMTP Email configuration
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "inventory-alerts@sode-edu.in"
    SMTP_ENABLED: bool = False

    # AI configuration
    GEMINI_API_KEY: str = ""


settings = Settings()
