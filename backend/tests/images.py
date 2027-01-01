import io

from PIL import Image, ImageDraw


def _jpeg(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=90)
    return buffer.getvalue()


def intraoral_photo(variant: int = 0) -> bytes:
    """Stylised open mouth: gingiva-coloured background with two rows of teeth."""
    image = Image.new("RGB", (640, 480), (170, 60, 70))
    draw = ImageDraw.Draw(image)
    draw.ellipse((40, 60, 600, 420), fill=(120, 30, 45))
    for i in range(8):
        x = 90 + i * 58
        draw.rounded_rectangle((x, 130 + variant, x + 52, 230), 8, fill=(240, 236, 225))
        draw.rounded_rectangle((x, 250, x + 52, 340), 8, fill=(235, 230, 215))
    return _jpeg(image)


def landscape_photo() -> bytes:
    image = Image.new("RGB", (640, 480), (90, 150, 230))
    ImageDraw.Draw(image).rectangle((0, 300, 640, 480), fill=(60, 140, 60))
    return _jpeg(image)
