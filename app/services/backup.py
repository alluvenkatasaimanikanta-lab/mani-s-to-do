"""Database backup / restore helpers."""
from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from ..config import BACKUP_DIR, DB_PATH


def list_backups() -> list[Path]:
    if not BACKUP_DIR.exists():
        return []
    files = [p for p in BACKUP_DIR.glob("momentum_*.db") if p.is_file()]
    return sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)


def create_backup(db=None, label: str = "manual") -> Path:
    """Safe copy of the live database, verified before it is kept."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = BACKUP_DIR / f"momentum_{label}_{stamp}.db"
    source = Path(DB_PATH)
    if db is not None:
        try:
            dest = sqlite3.connect(str(target))
            db.conn.backup(dest)
            dest.close()
        except Exception:
            if target.exists():
                target.unlink()
            raise
    else:
        shutil.copy2(source, target)
    check = sqlite3.connect(str(target))
    try:
        check.execute("SELECT COUNT(*) FROM settings").fetchone()
    finally:
        check.close()
    return target


def restore_backup(path: str | Path) -> None:
    """Copy a backup over the live database, keeping a safety copy first."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    check = sqlite3.connect(str(path))
    try:
        check.execute("SELECT COUNT(*) FROM settings").fetchone()
    finally:
        check.close()
    if Path(DB_PATH).exists():
        safety = BACKUP_DIR / f"pre_restore_{datetime.now():%Y%m%d_%H%M%S}.db"
        shutil.copy2(DB_PATH, safety)
    shutil.copy2(path, DB_PATH)
    for suffix in ("-wal", "-shm"):
        stray = Path(str(DB_PATH) + suffix)
        if stray.exists():
            stray.unlink()


def auto_backup_if_due(db=None) -> Path | None:
    """One automatic backup per day."""
    backups = list_backups()
    if backups:
        newest = datetime.fromtimestamp(backups[0].stat().st_mtime).date()
        if newest == datetime.now().date():
            return None
    try:
        return create_backup(db, "auto")
    except Exception:
        return None
