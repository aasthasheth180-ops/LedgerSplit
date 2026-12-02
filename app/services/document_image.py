from io import BytesIO
from zipfile import BadZipFile

from PIL import Image, ImageOps, UnidentifiedImageError


class InvalidDocumentImage(ValueError):
    pass


def normalize_image(content: bytes, *, max_pixels: int, max_dimension: int, max_bytes: int) -> bytes:
    if not content or len(content) > max_bytes:
        raise InvalidDocumentImage("Image exceeds the upload limit or is empty")
    try:
        with Image.open(BytesIO(content), formats=["PNG", "JPEG"]) as image:
            width, height = image.size
            if (
                max(width, height) > max_dimension or width * height > max_pixels
                or getattr(image, "n_frames", 1) != 1
            ):
                raise InvalidDocumentImage("Image dimensions or frame count exceed the limit")
            image.verify()
        with Image.open(BytesIO(content), formats=["PNG", "JPEG"]) as image:
            normalized = ImageOps.exif_transpose(image).convert("RGB")
            output = BytesIO()
            normalized.save(output, format="PNG")
            if output.tell() > max_bytes:
                raise InvalidDocumentImage("Normalized image exceeds the storage limit")
            return output.getvalue()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, BadZipFile) as exc:
        raise InvalidDocumentImage("Invalid PNG or JPEG image") from exc
