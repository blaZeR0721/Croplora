import re

from django.core.exceptions import ValidationError
import uuid
from io import BytesIO
from rest_framework import serializers
from PIL import Image, ImageOps
from django.core.files.base import ContentFile
import logging

logger = logging.getLogger("croplora")

MAX_IMAGE_BYTES = 2 * 1024 * 1024
MIN_IMAGE_SIDE = 200
MAX_IMAGE_SIDE = 4096
OUTPUT_IMAGE_SIDE = 800
JPEG_QUALITY = 85
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG"}

def process_profile_image(upload):
    try:
        upload.seek(0)
        image = Image.open(upload)
        image_format = image.format
        width, height = image.size
    except Exception:
        raise serializers.ValidationError("Upload a valid JPEG or PNG image.")

    if image_format not in ALLOWED_IMAGE_FORMATS:
        raise serializers.ValidationError("Only JPEG and PNG images are allowed.")

    if min(width, height) < MIN_IMAGE_SIDE:
        raise serializers.ValidationError(
            f"Image must be at least {MIN_IMAGE_SIDE}x{MIN_IMAGE_SIDE} pixels."
        )
    if max(width, height) > MAX_IMAGE_SIDE:
        raise serializers.ValidationError(
            f"Image must not exceed {MAX_IMAGE_SIDE}x{MAX_IMAGE_SIDE} pixels."
        )

    try:
        image.draft("RGB", (OUTPUT_IMAGE_SIDE, OUTPUT_IMAGE_SIDE))
        image = ImageOps.exif_transpose(image)

        has_alpha = image.mode in ("RGBA", "LA") or (
            image.mode == "P" and "transparency" in image.info
        )
        if has_alpha:
            rgba = image.convert("RGBA")
            background = Image.new("RGB", rgba.size, (255, 255, 255))
            background.paste(rgba, mask=rgba.getchannel("A"))
            image = background
        else:
            image = image.convert("RGB")

        image.thumbnail(
            (OUTPUT_IMAGE_SIDE, OUTPUT_IMAGE_SIDE), Image.Resampling.BILINEAR
        )

        buffer = BytesIO()
        image.save(buffer, format="JPEG", quality=JPEG_QUALITY)
        return ContentFile(buffer.getvalue(), name=f"{uuid.uuid4().hex}.jpg")
    except Exception:
        logger.exception("Profile image processing failed.")
        raise serializers.ValidationError(
            "Unable to process the image. Upload a different file."
        )
    
def validate_password_strength(password):
    """
    Validate that the password meets minimum requirements:
    - At least 8 characters
    - At least one uppercase letter
    - At least one lowercase letter
    - At least one digit
    - At least one special character
    """
    errors = []

    if len(password) < 8:
        errors.append("8+ chars")

    if not re.search(r"[A-Z]", password):
        errors.append("1 uppercase")

    if not re.search(r"[a-z]", password):
        errors.append("1 lowercase")

    if not re.search(r"[0-9]", password):
        errors.append("1 number")

    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        errors.append("1 special char")

    if errors:
        error_message = "Password must contain " + ", ".join(errors) + "."
        raise ValidationError(error_message)

    return password
