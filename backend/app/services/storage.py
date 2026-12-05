"""File storage: Supabase Storage when SUPABASE_SERVICE_ROLE_KEY is set, else a local folder (dev only).

Callers pass paths they built themselves (user id / record id), never user-supplied names.
"""
import base64
import hashlib
import hmac
import json
import time
from pathlib import Path
from urllib.parse import quote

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


def delete(paths: list[str]) -> None:
    """Remove files; missing ones are fine."""
    paths = [p for p in paths if p]
    if not paths:
        return
    s = get_settings()
    if s.supabase_service_role_key:
        url = f"{s.supabase_url.rstrip('/')}/storage/v1/object/{s.supabase_storage_bucket}"
        res = httpx.request("DELETE", url, json={"prefixes": paths}, timeout=30,
                            headers={"Authorization": f"Bearer {s.supabase_service_role_key}"})
        if res.status_code >= 400:
            raise StorageError(f"delete failed ({res.status_code})")
        return
    for p in paths:
        _local(p).unlink(missing_ok=True)


LINK_SECONDS = 600  # core rule 12: download links expire within 10 minutes


def signed_url(path: str, filename: str, api_base: str, download: bool = True) -> str:
    """A short-lived download link. Supabase signs it in production; in dev the API signs a link
    to GET /files/{token} (HMAC over path, filename and expiry)."""
    s = get_settings()
    if s.supabase_service_role_key:
        url, headers = _supabase(path)
        res = httpx.post(url.replace("/object/", "/object/sign/", 1), headers=headers, timeout=30,
                         json={"expiresIn": LINK_SECONDS})
        if res.status_code >= 400:
            raise StorageError(f"signing failed ({res.status_code})")
        url = f"{s.supabase_url.rstrip('/')}/storage/v1{res.json()['signedURL']}"
        return url + (f"&download={quote(filename)}" if download else "")
    claims = base64.urlsafe_b64encode(json.dumps(
        {"p": path, "f": filename, "d": download, "e": int(time.time()) + LINK_SECONDS}).encode()).decode().rstrip("=")
    return f"{api_base.rstrip('/')}/files/{claims}.{_sign(claims)}"


def open_signed(token: str) -> tuple[str, str, bool]:
    """(path, filename, as download) for a valid, unexpired local link; StorageError otherwise."""
    claims, _, sig = token.partition(".")
    if not sig or not hmac.compare_digest(sig, _sign(claims)):
        raise StorageError("bad link")
    data = json.loads(base64.urlsafe_b64decode(claims + "=" * (-len(claims) % 4)))
    if data["e"] < time.time():
        raise StorageError("link expired")
    return data["p"], data["f"], data.get("d", True)


def _sign(claims: str) -> str:
    key = get_settings().file_link_secret.encode()
    return base64.urlsafe_b64encode(hmac.new(key, claims.encode(), hashlib.sha256).digest()[:24]).decode().rstrip("=")
