"""Artwork and obstacle-safe patrols for the 1934 supporting cast."""
from functools import lru_cache
from pathlib import Path

from PIL import Image

from office import WALK_STEPS, pistol_tile, spawn_tile, tile_point
from investigation import MAX_ROOM_ACTORS
from rooms import CASE, ROOM_SPECS, ROOMS, ROOM_SOURCE_NAMES, EVIDENCE_TILES, dimensions, story_tile
from venues import _required_tiles, reachable

ATLAS = Path(__file__).with_name("cast-sheet.png")
FIGURES = ("Nora", "Voss", "operator", "henchman", "clerk", "porter", "singer", "dockworker")
HEIGHTS = (46,52,47,51,46,51,49,50)

# Each entry gives the preferred tile and whether the character faces left.
APPEARANCES = {
    "Records room": (("Nora", (4,3), False), ("clerk", (6,4), True)),
    "Switchboard": (("operator", (6,2), True), ("operator", (2,5), False)),
    "Voss's strongroom": (("Voss", (5,3), True), ("henchman", (6,5), True)),
    "Press archive": (("clerk", (4,2), False),),
    "Night porter": (("porter", (3,4), False),),
    "Brass Anchor": (("singer", (5,3), True), ("henchman", (6,5), False)),
    "Public bar": (("henchman", (2,2), False),),
    "Blue Note piano club": (("singer", (4,2), False),),
    "Red salon": (("singer", (5,3), True),),
    "Docks": (("dockworker", (2,4), False),),
    "Pier lookout": (("dockworker", (4,2), True),),
    "Customs desk": (("porter", (5,3), True),),
    "Machine floor": (("dockworker", (6,3), True),),
    "Mansion": (("henchman", (5,2), True),),
    "Box office": (("clerk", (3,2), False),),
    "Booking desk": (("porter", (3,3), False),),
    "Permit counter": (("clerk", (5,3), True),),
    "Grand Hotel": (("porter", (4,3), False), ("clerk", (6,5), True)),
    "Teller gallery": (("clerk", (4,3), True),),
    "Courtroom": (("porter", (6,4), True),),
    "Dispatch office": (("dockworker", (4,2), True),),
    "Nurses station": (("clerk", (4,3), False),),
    "City desk": (("operator", (4,2), True),),
    "Night market": (("dockworker", (2,4), False),),
    "Blind court": (("henchman", (4,3), True),),
}


@lru_cache(maxsize=1)
def figures():
    atlas = Image.open(ATLAS).convert("RGBA")
    result = {}
    for index,(name,height) in enumerate(zip(FIGURES,HEIGHTS)):
        col,row = index%4,index//4
        sprite = atlas.crop((col*atlas.width//4,row*atlas.height//2,
                             (col+1)*atlas.width//4,(row+1)*atlas.height//2))
        box = sprite.getchannel("A").point(lambda value: 255 if value>=112 else 0).getbbox()
        if not box:
            raise ValueError(f"Missing sprite for {name}")
        sprite = sprite.crop(box)
        width = round(sprite.width*height/sprite.height)
        sprite = sprite.resize((width,height),Image.Resampling.LANCZOS)
        sprite.putalpha(sprite.getchannel("A").point(lambda value: 255 if value>=112 else 0))
        result[name] = sprite
    return result


PATROL_FRAMES = 12
PATROL_BYTES = 1024


def _path(room, barriers, start, forbidden):
    """Choose a short loop, or a two-way route in a tight interior."""
    cols,rows=dimensions(room)

    def neighbors(tile):
        x,y = tile
        for direction in (0,3,2,1):
            dx,dy=WALK_STEPS[direction]
            target=x+dx,y+dy
            if not (0<target[0]<cols-1 and 0<target[1]<rows-1) or target in forbidden:
                continue
            if not barriers.get(target,0)&(1<<direction):
                yield target

    best = (start,)
    def visit(path):
        nonlocal best
        if len(path)>len(best):
            best = path
        if len(path)>=4 and start in neighbors(path[-1]):
            return path
        if len(path)==7:
            return None
        for choice in neighbors(path[-1]):
            if choice not in path:
                loop = visit((*path,choice))
                if loop:
                    return loop
        return None
    cycle = visit((start,))
    return cycle if cycle else (*best,*reversed(best[1:-1]))


def patrols(room, barriers):
    """Plan casts away from doorways, evidence tiles and each other."""
    title = ROOMS[room][0]
    actors=ROOM_SPECS[room].get("actors",()) if CASE else ()
    if CASE:
        appearances=[(CASE["people"][actor["person"]]["sprite"],(4+2*i,3+i),bool(i))
                     for i,actor in enumerate(actors)]
    else:
        appearances=APPEARANCES.get(ROOM_SOURCE_NAMES[room],())
    if not appearances:
        return []
    required = _required_tiles(room)
    if CASE and ROOM_SPECS[room].get("ammo") is not None:
        required.add(tuple(ROOM_SPECS[room]["ammo"]))
    if room==0:
        required.update((spawn_tile(),pistol_tile()))
    cols,rows = dimensions(room)
    clue_x,clue_y = EVIDENCE_TILES.get(room,story_tile(room))
    forbidden = set(required)
    routes = []
    free = reachable(room,barriers)
    # Do not let a stopped character close a critical passage. With two
    # people, check each possible pairing of occupied patrol squares too.
    forbidden.update(tile for tile in free-required
                     if not required<=reachable(room,{**barriers,tile:15}))
    reserved={tuple(actor["tile"]) for actor in actors if actor.get("tile") is not None}
    for index,(name,preferred,left) in enumerate(appearances):
        if name not in FIGURES:
            raise ValueError(f"{title}: unknown character sprite {name}.")
        actor=actors[index] if CASE else {}
        placed=tuple(actor["tile"]) if actor.get("tile") is not None else None
        if routes:
            earlier = {tile for _,route in routes for tile in route}
            forbidden.update(tile for tile in free-forbidden if any(
                not required<=reachable(room,{**barriers,tile:15,other:15})
                for other in earlier))
        excluded=forbidden | (reserved-{placed})
        candidates = sorted(free-excluded,
                            key=lambda tile: (sum(abs(a-b) for a,b in zip(tile,preferred)),tile))
        if placed is not None:
            if placed not in candidates:
                raise ValueError(f"{title}: choose a free character tile away from exits, clues and other characters.")
            candidates=[placed]
        if not actor.get("patrol",True) and candidates:
            routes.append((name,(candidates[0],)))
            forbidden.add(candidates[0])
            continue
        for start in candidates:
            if not (0<start[0]<cols-1 and 0<start[1]<rows-1):
                continue
            local = excluded
            if name=="Nora" and not CASE:
                local = forbidden | {(x,y) for x in range(cols) for y in range(rows)
                                     if abs(x-clue_x)+abs(y-clue_y)>3}
                if start in local:
                    continue
            route = _path(room,barriers,start,local)
            if len(route)>1:
                second_is_left = route[1][0]<start[0] or route[1][1]>start[1]
                if left!=second_is_left:
                    route = (route[0],*reversed(route[1:]))
                routes.append((name,route))
                forbidden.update(route)
                break
        else:
            if not candidates:
                raise ValueError(f"No walkable patrol for {name} in {title}")
            routes.append((name,(candidates[0],)))
            forbidden.add(candidates[0])
    return routes


def patrol_metadata(room, barriers, hostile):
    routes = patrols(room,barriers)
    assert len(routes)<=MAX_ROOM_ACTORS
    descriptors = bytearray((255,0,0,0)*MAX_ROOM_ACTORS)
    tracks = []
    for index,(name,route) in enumerate(routes):
        frames = bytearray()
        for segment,(start,stop) in enumerate(zip(route,(*route[1:],route[0]))):
            x0,y0 = tile_point(room,*start)
            x1,y1 = tile_point(room,*stop)
            delta=stop[0]-start[0],stop[1]-start[1]
            facing=WALK_STEPS.index(delta) if start!=stop else 0
            side = (0,5,5,0,10,15,0,5)[facing]
            for n in range(PATROL_FRAMES):
                x = round(x0+(x1-x0)*n/PATROL_FRAMES)
                y = round(y0+(y1-y0)*n/PATROL_FRAMES)
                phase = (1+segment%2) if 2<=n<=8 else 0
                tile = start if n<6 else stop
                frames.extend((x&255,x>>8,y,tile[0]|tile[1]<<4,side+phase))
        assert len(frames)<=PATROL_BYTES
        flags=int(name in hostile)
        schedule=0xf0
        if CASE:
            actor=ROOM_SPECS[room]["actors"][index]
            flags=int(actor["hostile"]) | int(actor["pursue"])<<1
            schedule=(actor["chapter"]-1)|((actor["until"]-1)<<4)
        descriptors[4*index:4*index+4] = (FIGURES.index(name),len(frames)//5,flags,schedule)
        tracks.append(frames.ljust(PATROL_BYTES,b"\0"))
    tracks.extend([bytes(PATROL_BYTES)]*(MAX_ROOM_ACTORS-len(tracks)))
    return descriptors,b"".join(tracks)
