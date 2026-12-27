from io import BytesIO
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from PIL import Image, ImageOps, UnidentifiedImageError

from apps.core.exceptions import LocalizedBadRequest
from apps.core.i18n import tr

ALLOWED_IMAGE_FORMATS = {"JPEG", "JPG", "PNG", "WEBP", "MPO"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
BANNER_DESKTOP_MAX_WIDTH = 1400
BANNER_MOBILE_MAX_WIDTH = 800
PRODUCT_MAX_WIDTH = 800
WEBP_QUALITY = 82
MAX_IMAGE_PIXELS = 25_000_000


def optimize_image_to_webp(
    uploaded_file,
    *,
    max_width: int = PRODUCT_MAX_WIDTH,
    quality: int = WEBP_QUALITY,
) -> tuple[bytes, int, int]:
    """Validate, EXIF-transpose, resize (downscale only), and encode an uploaded image as WebP."""
    if uploaded_file is None:
        raise LocalizedBadRequest(tr("Rasm fayli topilmadi.", "Файл изображения не найден."))

    size = getattr(uploaded_file, "size", None)
    if size is not None and size > MAX_UPLOAD_BYTES:
        raise LocalizedBadRequest(
            tr(
                "Rasm hajmi 5 MB dan oshmasligi kerak.",
                "Размер изображения не должен превышать 5 МБ.",
            )
        )

    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)
    raw = uploaded_file.read()
    if not raw or len(raw) > MAX_UPLOAD_BYTES:
        raise LocalizedBadRequest(
            tr(
                "Rasm fayli bo'sh yoki 5 MB dan katta.",
                "Файл изображения пустой или превышает 5 МБ.",
            )
        )

    prev_max_pixels = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        # First pass: verify integrity and format
        with Image.open(BytesIO(raw)) as probe:
            fmt = (probe.format or "").upper()
            if fmt not in ALLOWED_IMAGE_FORMATS:
                raise LocalizedBadRequest(
                    tr(
                        "Faqat JPEG, PNG yoki WebP rasmlar qabul qilinadi.",
                        "Поддерживаются только изображения JPEG, PNG или WebP.",
                    )
                )
            probe.verify()

        # Second pass: decode pixels, normalize orientation and color mode, resize, encode WebP
        with Image.open(BytesIO(raw)) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                img = img.convert("RGBA")
            elif img.mode != "RGB":
                img = img.convert("RGB")

            if img.width > max_width:
                new_height = max(1, int(round(img.height * (max_width / img.width))))
                img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)

            width, height = img.size
            out = BytesIO()
            img.save(out, format="WEBP", quality=quality, method=4)
            return out.getvalue(), width, height
    except LocalizedBadRequest:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise LocalizedBadRequest(
            tr(
                "Yaroqsiz yoki shikastlangan rasm fayli.",
                "Недопустимый или повреждённый файл изображения.",
            )
        )
    finally:
        Image.MAX_IMAGE_PIXELS = prev_max_pixels


def save_optimized_webp(
    uploaded_file,
    *,
    subdir: str,
    max_width: int = PRODUCT_MAX_WIDTH,
    quality: int = WEBP_QUALITY,
) -> str:
    """Validate & convert uploaded_file to WebP, persist under MEDIA_ROOT/<subdir>/, and return URL."""
    safe_subdir = Path(subdir).name
    webp_bytes, _, _ = optimize_image_to_webp(
        uploaded_file,
        max_width=max_width,
        quality=quality,
    )
    rel_path = f"{safe_subdir}/{uuid4().hex}.webp"
    saved_path = default_storage.save(rel_path, ContentFile(webp_bytes))
    media_url = (getattr(settings, "MEDIA_URL", "/media/") or "/media/").rstrip("/")
    return f"{media_url}/{saved_path.lstrip('/')}"
