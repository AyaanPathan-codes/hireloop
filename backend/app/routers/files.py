"""Dev-only file downloads for signed local links (production links point at Supabase Storage)."""
from fastapi import APIRouter
from fastapi.responses import Response

from app.core.errors import AppError
from app.services import storage

router = APIRouter(tags=["files"])
TYPES = {"pdf": "application/pdf", "tex": "application/x-tex"}


@router.get("/files/{token}", include_in_schema=False)
def download(token: str):
    try:
        path, filename, as_download = storage.open_signed(token)
        data = storage.read(path)
    except (storage.StorageError, ValueError, KeyError, OSError):
        raise AppError("LINK_EXPIRED", "This download link has expired. Download again from the app.", 404)
    return Response(data, media_type=TYPES.get(filename.rsplit(".", 1)[-1], "application/octet-stream"),
                    headers={"Content-Disposition": f'{"attachment" if as_download else "inline"}; filename="{filename}"',
                             "Cache-Control": "private, no-store"})
