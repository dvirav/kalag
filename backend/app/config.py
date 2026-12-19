import os
import secrets
from functools import lru_cache
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent


class Settings:
    def __init__(self) -> None:
        self.env = os.getenv("APP_ENV", "dev")  # dev | prod
        self.is_prod = self.env == "prod"

        url = os.getenv("DATABASE_URL", "")
        if not url:
            if self.is_prod:
                raise RuntimeError("DATABASE_URL חסר. בייצור חובה Postgres (Neon).")
            url = f"sqlite:///{BACKEND_DIR / 'data' / 'misdar.db'}"
        # Neon/Render נותנים postgres:// או postgresql:// — מכוונים לדרייבר psycopg 3
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://"):]
        self.database_url = url

        # קוד העריכה. בפיתוח יש ברירת מחדל; בייצור חובה להגדיר.
        self.edit_code = os.getenv("EDIT_CODE") or (None if self.is_prod else "1234")
        self.secret_key = os.getenv("SECRET_KEY") or (
            secrets.token_hex(32) if self.is_prod else "dev-secret-not-for-prod"
        )
        self.cookie_secure = self.is_prod
        self.cookie_days = int(os.getenv("COOKIE_DAYS", "365"))
        self.frontend_dist = Path(os.getenv("FRONTEND_DIST", str(ROOT_DIR / "frontend" / "dist")))


@lru_cache
def get_settings() -> Settings:
    return Settings()
