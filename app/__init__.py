from pathlib import Path


_CURRENT_DIR = Path(__file__).resolve().parent
_BACKEND_APP_DIR = _CURRENT_DIR.parent / "python-backend" / "app"

if _BACKEND_APP_DIR.exists():
    __path__.append(str(_BACKEND_APP_DIR))
