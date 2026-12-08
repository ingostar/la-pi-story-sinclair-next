"""Fonts shared by the game artwork and bitmap text."""
from functools import lru_cache
from pathlib import Path
import unicodedata
from PIL import ImageFont


@lru_cache
def font(size, face="Sans-Bold"):
    path = Path(__file__).with_name("fonts") / f"Liberation{face}.ttf"
    return ImageFont.truetype(str(path), size)


def bitmap_text(value, limit):
    value = value.translate(str.maketrans({"’":"'", "“":'"', "”":'"', "–":"-", "—":"-"}))
    value = unicodedata.normalize("NFKD", value).encode("ascii","ignore").decode()
    return "".join(c if 32 <= ord(c) <= 126 else " " for c in value)[:limit]
