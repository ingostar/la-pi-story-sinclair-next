"""Pixel artwork stored with the room design and shared by preview and build."""
from base64 import b64decode, b64encode
from functools import lru_cache
from io import BytesIO

from PIL import Image

OBJECT_SIZE = (160,144)
OBJECT_ORIGIN = (80,112)


@lru_cache(maxsize=32)
def decode(data, size):
    with Image.open(BytesIO(b64decode(data,validate=True))) as source:
        if source.format!='PNG' or source.size!=size:
            raise ValueError(f"Pixel art must be a PNG of {size[0]} by {size[1]} pixels.")
        return source.convert('RGBA')


def encode(image):
    stream=BytesIO()
    image.save(stream,format='PNG',optimize=True)
    return b64encode(stream.getvalue()).decode('ascii')


def override(key, size):
    from rooms import ART
    data=ART.get('images',{}).get(key)
    return decode(data,size) if data is not None else None


def artwork(key, original):
    edited=override(key,original.size)
    if edited is None:
        return original
    if original.mode=='RGBA':
        return edited.copy()
    return Image.alpha_composite(original.convert('RGBA'),edited).convert(original.mode)
