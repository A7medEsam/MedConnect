import logging
import math
import os
from pathlib import Path
import secrets
import sys
from typing import Tuple
from dotenv import dotenv_values
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("medconnect.config")

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(os.environ["LOCALAPPDATA"]) / "MedConnect"
    if os.environ.get("LOCALAPPDATA")
    else Path.home() / ".medconnect"
)
APP_DIR = Path(
    os.environ.get("MEDCONNECT_DATA_DIR")
    or (DEFAULT_DATA_DIR if getattr(sys, "frozen", False) else BACKEND_DIR)
)
APP_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_PATH = APP_DIR / "medconnect.db"
UPLOAD_PATH = APP_DIR / "uploads"
ENV_FILE_PATH = Path(
    os.environ.get("MEDCONNECT_ENV_FILE")
    or (APP_DIR / "ai.env" if getattr(sys, "frozen", False) else BACKEND_DIR / ".env")
)


def _default_secret_key() -> str:
    if not getattr(sys, "frozen", False):
        return "dev-secret-key-change-in-production"

    secret_path = APP_DIR / "secret.key"
    try:
        return secret_path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        secret = secrets.token_urlsafe(48)
        try:
            with secret_path.open("x", encoding="utf-8") as secret_file:
                secret_file.write(secret)
        except FileExistsError:
            return secret_path.read_text(encoding="utf-8").strip()
        return secret


if getattr(sys, "frozen", False) and not ENV_FILE_PATH.exists():
    ENV_FILE_PATH.write_text(
        "# MedConnect AI settings. Add your Gemini API key, then restart MedConnect.\n"
        "GEMINI_API_KEY=\n"
        "GEMINI_MODEL=gemini-3.8-flash\n",
        encoding="utf-8",
    )


class Settings(BaseSettings):
    """Application settings loaded from backend/.env and environment variables."""

    model_config = SettingsConfigDict(env_file=str(ENV_FILE_PATH), extra="ignore")

    SECRET_KEY: str = _default_secret_key()
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.8-flash"
    GEMINI_CHAT_TIMEOUT_SECONDS: float = 45.0
    GEMINI_REPORT_TIMEOUT_SECONDS: float = 90.0

    DATABASE_URL: str = f"sqlite:///{DATABASE_PATH.as_posix()}"
    UPLOAD_DIR: str = str(UPLOAD_PATH)
    MAX_UPLOAD_SIZE: int = 20971520  # 20 MB

    CORS_ORIGINS: str = "http://localhost:5173"


def get_settings() -> Settings:
    """Return fresh settings anchored to backend/.env (restarting backend is still recommended after .env edits)."""
    return Settings()


def resolve_gemini_config() -> Tuple[str, str, bool]:
    """Resolve Gemini configuration from process environment, then the local env file."""
    dotenv_map = dotenv_values(ENV_FILE_PATH) if ENV_FILE_PATH.exists() else {}

    env_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    dot_key = (dotenv_map.get("GEMINI_API_KEY") or "").strip()
    api_key = env_key or dot_key

    env_model = (os.environ.get("GEMINI_MODEL") or "").strip()
    dot_model = (dotenv_map.get("GEMINI_MODEL") or "").strip()
    model_name = env_model or dot_model or "gemini-3.8-flash"

    google_key_present = bool((os.environ.get("GOOGLE_API_KEY") or "").strip())
    return api_key, model_name, google_key_present


def _read_float_setting(name: str, default: float, maximum: float) -> float:
    dotenv_map = dotenv_values(ENV_FILE_PATH) if ENV_FILE_PATH.exists() else {}
    raw = (os.environ.get(name) or dotenv_map.get(name) or "").strip()
    if not raw:
        return default

    try:
        value = float(raw)
    except ValueError:
        logger.warning("Ignoring invalid %s value; using default %.1f seconds.", name, default)
        return default

    if not math.isfinite(value) or value <= 0:
        logger.warning("Ignoring invalid %s value; using default %.1f seconds.", name, default)
        return default
    if value < 1:
        logger.warning("%s is below the 1-second minimum; using 1 second.", name)
        return 1.0
    if value > maximum:
        logger.warning(
            "%s exceeds the frontend request window; limiting it to %.1f seconds.",
            name,
            maximum,
        )
        return maximum
    return value


def get_timeout_config() -> Tuple[float, float, float]:
    """Return AI deadlines and the frontend's fixed upload deadline in seconds."""
    return (
        _read_float_setting("GEMINI_CHAT_TIMEOUT_SECONDS", 45.0, 45.0),
        _read_float_setting("GEMINI_REPORT_TIMEOUT_SECONDS", 90.0, 90.0),
        30.0,
    )
