import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[2]
ENV_PATH = BASE_DIR / "python-backend" / ".env"

if ENV_PATH.exists():
    load_dotenv(ENV_PATH)


DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", "test"),
    "database": os.getenv("DB_NAME", "info_edu"),
}

JWT_SECRET = os.getenv("JWT_SECRET", "info-edu-secret-key")
PORT = int(os.getenv("PORT", "8001"))
