"""Build four slim detective views from the MovieNEW-derived RGBA sheet."""
from pathlib import Path

from PIL import Image

SPRITE_SIZE = (34, 52)
SHEET = Path(__file__).with_name("detective-sheet.png")


def detective_frames():
    sheet = Image.open(SHEET).convert("RGBA")
    width, height = sheet.size
    result = []
    for direction in range(4):
        row = 0 if direction in (0, 2) else 1
        mirror = direction in (1, 2)
        frames = []
        for pose, col in enumerate((0, 1, 2, 0, 0, 0, 3)):
            cell = sheet.crop((width*col//4, height*row//2,
                               width*(col+1)//4, height*(row+1)//2))
            bounds = cell.getchannel("A").point(lambda a: 255 if a >= 112 else 0).getbbox()
            crop = cell.crop(bounds)
            # Keep one scale across all poses. Anchor to the standing torso,
            # so wide steps do not tug the actor's body sideways.
            scale = 50/(381 if row == 0 else 373)
            size = (min(SPRITE_SIZE[0], round(crop.width*scale)), round(crop.height*scale))
            sprite = Image.new("RGBA", SPRITE_SIZE)
            left = round(17+(bounds[0]-218)*scale)
            left = max(0,min(SPRITE_SIZE[0]-size[0],left))
            bob = int(pose in (3,4))
            sprite.paste(crop.resize(size, Image.Resampling.LANCZOS),
                         (left, 50-size[1]-bob))
            if mirror:
                sprite = sprite.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            frames.append(sprite)
        result.append(frames)
    return result


def sprite_palette(frames, unavailable):
    pixels = [p[:3] for facing in frames for sprite in facing
              for p in sprite.getdata() if p[3] >= 112]
    swatch = Image.new("RGB", (len(pixels), 1))
    swatch.putdata(pixels)
    wanted = [i for i in range(32, 240) if i not in unavailable][:30]
    palette = swatch.quantize(colors=len(wanted)).getpalette()
    colours = {}
    for n, index in enumerate(wanted):
        r,g,b = ((v*7+127)//255 for v in palette[3*n:3*n+3])
        if (r<<5 | g<<2 | b>>1) == 0xe3:
            b = 5
        colours[index] = (r,g,b)
    return colours


def indexed_sprite(image, colours):
    expanded = {index: tuple((v*255+3)//7 for v in rgb) for index, rgb in colours.items()}
    def index(p):
        if p[3] < 112:
            return 0
        r,g,b,_ = p
        return min(expanded, key=lambda i: (expanded[i][0]-r)**2
                   + (expanded[i][1]-g)**2 + (expanded[i][2]-b)**2)
    return Image.frombytes("L", image.size, bytes(map(index, image.getdata())))
