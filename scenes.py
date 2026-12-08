"""Map art, room rendering, and projected map markers."""
from pathlib import Path

from typography import font as game_font
from PIL import Image, ImageDraw

from office import tile_point
from rooms import CASE, LOCATIONS, ROOM_DISTRICTS
from design import compiled
from office import room_barriers
from wide import WIDTH, HEIGHT


def position(index, x, y):
    return tile_point(index,x,y)


def background(index):
    return compiled(index)[0]


def room_geometry(index):
    _,depth,_,fixed,_ = compiled(index)
    return room_barriers(index,fixed),depth


def marker(draw, x, y):
    draw.polygon([(x,y-7),(x+4,y-3),(x,y+1),(x-4,y-3)],
                 fill="#f4ca68",outline="#43343d")


def case_coordinates():
    from rooms import ROOM_SPECS, door_grid
    grid=door_grid(ROOM_SPECS)
    xs,ys=zip(*grid.values())
    scale=min(16,280/max(1,max(xs)-min(xs)),132/max(1,max(ys)-min(ys)))
    cx,cy=(min(xs)+max(xs))/2,(min(ys)+max(ys))/2
    return {room:(round(160+(x-cx)*scale),round(96+(y-cy)*scale)) for room,(x,y) in grid.items()}


def case_map():
    from rooms import ROOMS, ROOM_SPECS
    image=Image.new("RGB",(WIDTH,HEIGHT),"#1b1c29")
    draw=ImageDraw.Draw(image)
    coords=case_coordinates()
    draw.text((10,5),"ROOM MAP",font=game_font(16),fill="#ffdf9f")
    draw.text((233,9),"M CLOSE",font=game_font(10),fill="#ffdf9f")
    for i,(_,links,_,_) in enumerate(ROOMS):
        origin=coords[ROOM_SPECS[i]["id"]]
        for linked in links:
            if linked>i:
                draw.line((origin,coords[ROOM_SPECS[linked]["id"]]),fill="#8f8c9d",width=2)
    colors=("#c88e77","#8fbdbe","#c3b277","#aaa0d5","#98bd8b")
    districts=tuple(LOCATIONS)
    for spec in ROOM_SPECS:
        x,y=coords[spec["id"]]
        color=colors[districts.index(spec["district"])%len(colors)]
        draw.rectangle((x-3,y-3,x+3,y+3),fill=color,outline="#554858")
    draw.line((10,175,310,175),fill="#ad9169")
    for row,label in enumerate(("YOU","SE","NW","SW","NE")):
        draw.text((14,180+14*row),label,font=game_font(10),fill="#ffdf9f")
    return image


def map_image(page):
    if CASE:
        return case_map()

    source = Image.open(Path(__file__).resolve().parent / "atlas" / f"Map{page+1}.png").convert("RGB")
    result = Image.new("RGB", (WIDTH,HEIGHT), "#12101f")
    result.paste(source.resize((WIDTH,228), Image.Resampling.LANCZOS), (0,0))
    draw = ImageDraw.Draw(result)
    font = game_font(10)
    draw.text((9,230), f"ATLAS {page+1}/3   O / P TO TURN   M TO CLOSE", font=font, fill="#ffe09a")
    draw.text((9,242), "YOUR LOCATION:", font=font, fill="#d1c3ae")
    return result


def coordinates(index):
    if CASE:
        from rooms import ROOM_SPECS
        return [case_coordinates()[ROOM_SPECS[index]["id"]],(65535,255),(65535,255)]
    return [(round(x*WIDTH/1300), round(y*228/867)) if p else (65535,255)
            for p in LOCATIONS[ROOM_DISTRICTS[index]] for x,y in [p or (0,0)]]
