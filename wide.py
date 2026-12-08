"""Native Spectrum Next Layer 2 asset dimensions and coordinate conversion."""
from PIL import Image

WIDTH = 320
HEIGHT = 256
FLOOR_HEIGHT = 208


def column_bytes(image):
    return image.transpose(Image.Transpose.TRANSPOSE).tobytes()


def wide_point(x, y):
    return round(x * 5 / 4), round(y * 4 / 3)


def wide_rect(box):
    return (*wide_point(*box[:2]), *wide_point(*box[2:]))
