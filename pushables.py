"""Validate maps and pack movable scenery for the Spectrum Next."""
from collections import deque
from functools import lru_cache
from math import ceil, floor

from PIL import Image, ImageDraw

import office as o
import rooms
import venues as v
from design import (
    FLOORS, WALLS, MAX_MOVABLE, MODELS, WEIGHT_FIXED, compiled, from_item,
    fits_floor, overlap, span_needed,
)
from wide import WIDTH,FLOOR_HEIGHT,column_bytes

PROP_DESCRIPTOR = 16
SPRITE_PAGE_BYTES = 8192


def _bounds_at(bounds,dx,dy):
    left,top,right,bottom=bounds
    return left+dx,top+dy,right+dx,bottom+dy


def blocked_floor(room,fixed,movables):
    return o.room_barriers(room,(*fixed,*(rect for prop,_ in movables for rect in prop.collision_bounds)))


@lru_cache(maxsize=2)
def plans(room):
    with o.projecting(room):
        return _plans(room)


def _plans(room):
    image,depth,pickup,fixed,movables = compiled(room)
    title = rooms.ROOMS[room][0]
    spec = rooms.ROOM_SPECS[room]
    if spec["floor"] not in FLOORS or spec["wall"] not in WALLS:
        raise ValueError(f"{title}: unknown floor or wall design.")
    if len(movables)>MAX_MOVABLE:
        raise ValueError(f"{title}: use at most {MAX_MOVABLE} movable items.")
    for entry in spec["items"]:
        if (entry["model"] not in MODELS and entry["model"] not in rooms.ART.get("models",{})
                or type(entry["weight"]) is not int or not 1<=entry["weight"]<=9):
            raise ValueError(f"{title}: use valid items and weights from 1 to 9.")

    if any(overlap(p.collision_box,q.collision_box,.025)
           for idx,(p,_) in enumerate(movables) for q,_ in movables[idx+1:]):
        raise ValueError(f"{title}: two movable items overlap.")
    mask=blocked_floor(room,fixed,movables)
    required=span_needed(room)
    start=o.spawn_tile() if room==0 else None
    if not required<=v.reachable(room,mask,start):
        raise ValueError(f"{title}: furniture blocks a doorway or a story tile.")

    packed = []
    for prop,entry in movables:
        cols,rows=rooms.dimensions(room)
        tx,ty=o.world_tile(room,entry["x"],entry["y"])
        x,y=o._axis_position(room,tx,0),o._axis_position(room,ty,1)
        bounds=prop.collision_box
        visual=prop.silhouette_bounds
        half_x=max(x-bounds[0],bounds[2]-x)
        half_y=max(y-bounds[1],bounds[3]-y)
        step_x=step_y=o.tile_pitch(room)
        radius_x=floor((half_x+o.PLAYER_CLEARANCE)/step_x)
        radius_y=floor((half_y+o.PLAYER_CLEARANCE)/step_y)
        layer=Image.new("RGBA",(WIDTH,FLOOR_HEIGHT))
        prop.draw(ImageDraw.Draw(layer),None)
        box=layer.getbbox()
        if box is None:
            raise ValueError(f"{title}: {entry['model']} has no visible artwork.")
        sprite=layer.crop(box)
        px,py=o.tile_point(room,tx,ty)
        near=o.point(*visual[2:])[1]-py
        dx,dy=box[0]-px,box[1]-py-near
        if not all(-128<=n<128 for n in (dx,dy,near)):
            raise ValueError(f"{title}: movable item is too large.")
        allowed={}
        for yy in range(rows):
            for xx in range(cols):
                dist_x,dist_y=(xx-tx)*step_x,(yy-ty)*step_y
                moved=_bounds_at(bounds,dist_x,dist_y)
                if not fits_floor(room,moved,.0001) or not fits_floor(room,_bounds_at(visual,dist_x,dist_y),.0001):
                    continue
                if any(overlap(moved,rect,.02) for rect in fixed):
                    continue
                foot_x,foot_y=o.tile_point(room,xx,yy)
                if not (0<=foot_x+dx<=WIDTH-sprite.width and
                        0<=foot_y+dy+near<=FLOOR_HEIGHT-sprite.height):
                    continue
                if any(abs(rx-xx)<=radius_x and abs(ry-yy)<=radius_y for rx,ry in required):
                    continue
                barriers=o.room_barriers(room,(*fixed,*(_bounds_at(r,dist_x,dist_y) for r in prop.collision_bounds)))
                if required<=v.reachable(room,barriers,start):
                    allowed[xx,yy]=moved
        if (tx,ty) not in allowed:
            raise ValueError(f"{title}: move the movable {entry['model']} away from walls, doors or other furniture.")
        moves=bytearray(128)
        for tile,first in allowed.items():
            xx,yy=tile
            for direction,(step_x,step_y) in enumerate(o.STEP_DIRECTIONS):
                target=(xx+step_x,yy+step_y)
                if target not in allowed:
                    continue
                second=allowed[target]
                sweep=(min(first[0],second[0]),min(first[1],second[1]),
                       max(first[2],second[2]),max(first[3],second[3]))
                if not any(overlap(sweep,r,.02) for r in fixed):
                    moves[yy*rooms.GRID_STRIDE+xx] |= 1<<direction
        descriptor=(tx|ty<<4,entry["weight"],radius_x,radius_y,sprite.width,sprite.height,dx&255,dy&255,near&255)
        packed.append((descriptor,moves,sprite))
    if sum(sprite.width*sprite.height for _,_,sprite in packed)>SPRITE_PAGE_BYTES:
        raise ValueError(f"{title}: movable artwork exceeds the room's 8 KiB sprite budget.")
    return packed


def resolve_clue(room):
    clue = rooms.EVIDENCE_BY_ROOM.get(room)
    if clue is None:
        return None
    _,_,_,fixed,movable=compiled(room)
    start=o.spawn_tile() if room==0 else None
    reachable=v.reachable(room,blocked_floor(room,fixed,movable),start)
    if clue["tile"] is not None:
        x,y=clue["tile"]
        cols,rows=rooms.dimensions(room)
        if not (0<=x<cols and 0<=y<rows):
            raise ValueError(f"{clue['name']}: place it inside {rooms.ROOMS[room][0]}.")
        if (room==0 and (x,y)==o.pistol_tile()) or (room==5 and not rooms.CASE and (x,y)==rooms.story_tile(room)):
            raise ValueError(f"{clue['name']}: that tile has a story interaction already.")
        if (x,y) not in reachable:
            raise ValueError(f"{clue['name']}: select a tile the detective can reach.")
        return x,y
    free=reachable-span_needed(room)
    center=rooms.story_tile(room)
    if not free:
        raise ValueError(f"{clue['name']}: leave an open tile in {rooms.ROOMS[room][0]}.")
    return min(free,key=lambda tile:(sum(abs(a-b) for a,b in zip(tile,center)),tile))


def validate_design():
    from cast import patrols
    if any(spec is None for spec in rooms.ROOM_SPECS):
        raise ValueError("Select a room design before building.")
    if rooms.CASE:
        rooms.door_grid(rooms.ROOM_SPECS)
    seen={0}
    todo=deque([0])
    while todo:
        room=todo.popleft()
        for dest in rooms.ROOMS[room][1]:
            if dest>=0 and dest not in seen:
                seen.add(dest)
                todo.append(dest)
    if len(seen)!=len(rooms.ROOMS):
        names=", ".join(rooms.ROOMS[i][0] for i in range(len(rooms.ROOMS)) if i not in seen)
        raise ValueError(f"Connect these rooms to the office: {names}")
    compiled.cache_clear()
    plans.cache_clear()
    if any(clue["required"] and clue["room"] is None for clue in rooms.EVIDENCE):
        raise ValueError("Place every required clue before building.")
    key=rooms.EVIDENCE[6]
    if any(clue["required"] and clue["lock"]=="Brass key" for clue in rooms.EVIDENCE):
        if key["room"] is None or key["lock"]=="Brass key":
            raise ValueError("Place the brass key somewhere that does not require the key.")
    rooms.EVIDENCE_TILES.clear()
    for room in rooms.EVIDENCE_BY_ROOM:
        rooms.EVIDENCE_TILES[room]=resolve_clue(room)
        ammo=rooms.ROOM_SPECS[room].get("ammo")
        if ammo is not None and tuple(ammo)==rooms.EVIDENCE_TILES[room]:
            raise ValueError(f"{rooms.ROOMS[room][0]}: place the clue and the ammo on different tiles.")
    for room in range(len(rooms.ROOMS)):
        plans(room)
        if rooms.CASE and rooms.ROOM_SPECS[room].get("actors"):
            _,_,_,fixed,movable=compiled(room)
            patrols(room,blocked_floor(room,fixed,movable))


def pack(room, table):
    descriptors=bytearray((255,)+ (0,)*15)*MAX_MOVABLE
    masks=bytearray(128*MAX_MOVABLE)
    pixels=bytearray()
    palette=[tuple((channel*255+3)//7 for channel in colour) for colour in table]
    cache={}
    for index,(desc,moves,sprite) in enumerate(plans(room)):
        address=0xc000+len(pixels)
        start=index*PROP_DESCRIPTOR
        descriptors[start:start+11]=(*desc,address&255,address>>8)
        prop,entry = compiled(room)[4][index]
        l,t,r,b = prop.collision_box
        pitch=o.tile_pitch(room)
        descriptors[start+11:start+13]=(ceil((r-l)*4/pitch),ceil((b-t)*4/pitch))
        l,t,r,b = prop.silhouette_bounds
        with o.projecting(room):
            descriptors[start+13]=(o.point(r,b)[0]-o.point((l+r)/2,(t+b)/2)[0])&255
        masks[index*128:(index+1)*128]=moves
        indexed=Image.new("L",sprite.size)
        codes=[]
        for r,g,b,a in sprite.getdata():
            if a<112:
                codes.append(0)
                continue
            rgb=r,g,b
            if rgb not in cache:
                cache[rgb]=min(range(1,256), key=lambda i:sum((x-y)**2 for x,y in zip(rgb,palette[i])))
            codes.append(cache[rgb])
        indexed.putdata(codes)
        pixels.extend(column_bytes(indexed))
    return descriptors+masks, bytes(pixels).ljust(SPRITE_PAGE_BYTES,b"\0")
