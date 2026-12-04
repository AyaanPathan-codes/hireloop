"""File storage: Supabase Storage when SUPABASE_SERVICE_ROLE_KEY is set, else a local folder (dev only).

Callers pass paths they built themselves (user id / record id), never user-supplied names.
"""
from pathlib import Path

import httpx

from app.core.config import get_settings


class StorageError(Exception):
    pass


def _supabase(path: str) -> tuple[str, dict]:
    s = get_settings()
    url = f"{s.supabase_url.rstrip('/')}/storage/v1/object/{s.supabase_storage_bucket}/{path}"
    return url, {"Authorization": f"Bearer {s.supabase_service_role_key}"}


def _local(path: str) -> Path:
    root = Path(get_settings().local_storage_dir).resolve()
    full = (root / path).resolve()
    if root not in full.parents:
        raise StorageError("invalid storage path")
    return full


def save(path: str, data: bytes, content_type: str) -> None:
    if get_settings().supabase_service_role_key:
        url, headers = _supabase(path)
        res = httpx.post(url, content=data, timeout=30,
                         headers={**headers, "Content-Type": content_type, "x-upsert": "true"})
        if res.status_code >= 400:
            raise StorageError(f"upload failed ({res.status_code})")
        return
    full = _local(path)
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_bytes(data)


def read(path: str) -> bytes:
    if get_settings().supabase_service_role_key:
        url, headers = _supabase(path)
        res = httpx.get(url, headers=headers, timeout=30)
        if res.status_code >= 400:
            raise StorageError(f"download failed ({res.status_code})")
        return res.content
    return _local(path).read_bytes()
