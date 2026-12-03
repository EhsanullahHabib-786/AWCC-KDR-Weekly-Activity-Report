"""Path helpers that work both from source and inside the PyInstaller .exe."""
import os
import sys
from pathlib import Path


def resource_path(relative: str) -> Path:
    """Bundled read-only file (assets/, schema.sql). Works in dev and in the frozen .exe."""
    base = getattr(sys, "_MEIPASS", None)
    root = Path(base) if base else Path(__file__).resolve().parent.parent
    return root / relative


def user_data_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    d = Path(appdata) / "AWCC_Power_App" if appdata else Path.home() / ".awcc_power_app"
    d.mkdir(parents=True, exist_ok=True)
    return d


def db_path() -> Path:
    override = os.environ.get("AWCC_DB_PATH")
    return Path(override) if override else user_data_dir() / "awcc_power.db"


def logo_path() -> Path | None:
    p = resource_path("assets/awcc_logo.png")
    return p if p.exists() else None
