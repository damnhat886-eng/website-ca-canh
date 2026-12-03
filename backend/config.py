import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_DIR = BASE_DIR / "database"
FRONTEND_DIR = BASE_DIR / "frontend"

PORT = int(os.environ.get("PORT", "8000"))
HOST = os.environ.get("HOST", "0.0.0.0")
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
SQLITE_PATH = os.environ.get("SQLITE_PATH", str(DATABASE_DIR / "aquabio.sqlite"))
JWT_SECRET = os.environ.get("JWT_SECRET", "aquabio-ictu-h01-dev-secret-change-in-prod")
JWT_EXPIRES_SECONDS = int(os.environ.get("JWT_EXPIRES_SECONDS", "86400"))
CORS_ORIGIN = os.environ.get("CORS_ORIGIN", "*")
AUTO_SEED = os.environ.get("AUTO_SEED", "true").lower() in ("1", "true", "yes")
