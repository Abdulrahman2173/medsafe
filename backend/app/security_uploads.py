from fastapi import HTTPException

_MAGIC = [(b"\xff\xd8\xff", "jpeg"), (b"\x89PNG\r\n\x1a\n", "png"), (b"RIFF", "webp")]


def sniff_image(data: bytes) -> str:
    for sig, kind in _MAGIC:
        if data.startswith(sig) and (kind != "webp" or data[8:12] == b"WEBP"):
            return kind
    raise HTTPException(415, "Unsupported file type. Upload a JPEG, PNG or WebP image.")
