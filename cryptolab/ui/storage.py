"""Local persistent preferences, immutable model versions and trade-plan drafts."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

STATE_DIR = Path(os.environ.get("CRYPTOLAB_STATE_DIR", Path(__file__).resolve().parents[2] / ".cryptolab"))


def preferences() -> dict:
    path = STATE_DIR / "preferences.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_preferences(settings: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    path = STATE_DIR / "preferences.json"
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=STATE_DIR, delete=False) as temp:
        temporary_path = Path(temp.name)
        json.dump(settings, temp, ensure_ascii=False, indent=2)
    try:
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)


def records(collection: str) -> list[dict]:
    """Read records in reverse creation order."""
    found = [json.loads(path.read_text(encoding="utf-8"))
             for path in (STATE_DIR / collection).glob("*.json")]
    return sorted(found, key=lambda item: item["created_at"], reverse=True)


def save_record(collection: str, content: dict) -> dict:
    """Append a separate immutable record with an independent ID."""
    directory = STATE_DIR / collection
    directory.mkdir(parents=True, exist_ok=True)
    record = {**content, "id": uuid4().hex, "created_at": datetime.now(timezone.utc).isoformat()}
    with (directory / f"{record['id']}.json").open("x", encoding="utf-8") as target:
        json.dump(record, target, ensure_ascii=False, indent=2)
    return record
