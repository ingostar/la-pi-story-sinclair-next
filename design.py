"""Room design, furniture catalogue, and renderer shared by the editor and game build."""
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

import rooms
import office as o
import venues as v
from wide import WIDTH, HEIGHT, FLOOR_HEIGHT
from pixel_assets import OBJECT_ORIGIN, OBJECT_SIZE, artwork, override

PROJECT = Path(__file__).resolve().parent
DESIGN_PATH = PROJECT / "falcon-design.json"
HOUSE_WALL = "House exterior wall"
WALL_OBJECTS = frozenset(("painting","mirror","meter"))
WALLS = {"Green paneling":"#26383a", "Slate paneling":"#373b42",
         "Blue paneling":"#293e48", "Plum paneling":"#483e49",
         "Warm plaster":"#4f453d", HOUSE_WALL:"#252738", "Open air":None}
FLOORS = ("Oak boards", "Ceramic tile", "Concrete slabs", "Pier decking", "Street paving", "Grass")
MODELS = tuple(sorted(set(v.MODELS) | set(v.SHARED)))
PISTOL_TABLE = (o.TABLE_CENTRE[0]-.85,o.TABLE_CENTRE[1]-.48,
                o.TABLE_CENTRE[0]+.85,o.TABLE_CENTRE[1]+.48)
WEIGHT_FIXED = 9
MAX_MOVABLE = 2


def catalogue():
    return sorted(name for name in (*MODELS,*rooms.ART.get("models",{})) if name!=HOUSE_WALL)


def wall_object(name):
    return name==HOUSE_WALL or name in WALL_OBJECTS or rooms.ART.get("models",{}).get(name,{}).get("kind")=="wall"


def model_sprite(name,rotation):
    image=Image.new("RGBA",OBJECT_SIZE)
    if name in MODELS:
        with o.projecting(0):
            scratch=Image.new("RGBA",(WIDTH,FLOOR_HEIGHT))
            v.place(name,(4,4),rotation).draw(ImageDraw.Draw(scratch),None)
            x,y=o.point(4,4)
            left,top=x-OBJECT_ORIGIN[0],y-OBJECT_ORIGIN[1]
            image=scratch.crop((left,top,left+OBJECT_SIZE[0],top+OBJECT_SIZE[1]))
    return artwork(f"object/{name}/{rotation}",image)


def place_model(name,xy,rotation):
    if name in MODELS:
        prop=v.place(name,xy,rotation)
    else:
        width,length=rooms.ART["models"][name]["size"]
        base=(-width/2,-length/2,width/2,length/2)
        prop=o.Furniture(None,(base,),o.FurniturePose(*xy,rotation))
    collision = rooms.ART.get("collisions", {}).get(name)
    if collision is not None:
        width, length = collision
        left, top, right, bottom = _footprint(prop)
        cx, cy = (left+right)/2, (top+bottom)/2
        prop = replace(prop, collision=(cx-width/2, cy-length/2, cx+width/2, cy+length/2))
    edited=override(f"object/{name}/{rotation}",OBJECT_SIZE)
    if edited is None and prop.render is not None:
        return prop

    def paint(draw,depth,pose):
        if edited is None:
            return
        left,top,right,bottom=pose.bounds(footprint)
        x,y=o.point((left+right)/2,(top+bottom)/2)
        scale=o._VIEW.get()[0]
        sprite=edited.resize(tuple(round(p*scale) for p in OBJECT_SIZE),Image.Resampling.NEAREST)
        position=(x-round(OBJECT_ORIGIN[0]*scale),y-round(OBJECT_ORIGIN[1]*scale))
        draw._image.alpha_composite(sprite,position)
        if depth is not None:
            depth._image.paste(255,position,sprite.getchannel("A"))

    footprint = _footprint(prop)
    return replace(prop,render=paint)


def _footprint(prop):
    left, top, right, bottom = zip(*prop.footprints)
    return min(left), min(top), max(right), max(bottom)


def default_collision_size(name):
    if name not in MODELS:
        return tuple(rooms.ART["models"][name]["size"])
    left, top, right, bottom = _footprint(v.place(name, (0, 0), 0))
    return right-left, bottom-top


def doors(room):
    image = Image.new("RGBA",(WIDTH,FLOOR_HEIGHT))
    depth = Image.new("L",(WIDTH,HEIGHT))
    outside = rooms.outdoors(room)
    with o.projecting(room):
        posts = o._draw_doorways(room,image,depth,foreground=False,freestanding=outside)
        posts.extend(o._draw_doorways(room,image,depth,foreground=True,freestanding=outside))
    return posts


def span_needed(room):
    targets = v._required_tiles(room)
    ammo=rooms.ROOM_SPECS[room].get("ammo") if rooms.ROOM_SPECS[room] else None
    if ammo is not None:
        targets.add(tuple(ammo))
    if room==0:
        targets.discard(rooms.story_tile(room))
        targets.update((o.spawn_tile(),o.pistol_tile()))
    return targets


def ammo_icon():
    image=Image.new("RGBA",(14,12))
    draw=ImageDraw.Draw(image)
    draw.rectangle((1,4,12,10),fill="#45323a",outline="#e1ad52")
    for x in (3,6,9):
        draw.rectangle((x,1,x+1,7),fill="#f3cb78")
    return artwork("pickup/ammo",image)


def pistol_art():
    with o.projecting(0):
        offset=o.pistol_offset()
        x,y=o.point(*(value+delta for value,delta in zip(o.TABLE_CENTRE,offset)),12)
        layer=Image.new("RGBA",(WIDTH,FLOOR_HEIGHT))
        o._draw_pistol(ImageDraw.Draw(layer),offset=offset)
    return artwork("pickup/pistol",layer.crop((x-10,y-5,x+10,y+8)))


def centre(prop):
    l,t,r,b = prop.silhouette_bounds
    return (l+r)/2,(t+b)/2


def item(name, prop, weight=9):
    x,y = centre(prop)
    return {"model":name,"x":round(x,4),"y":round(y,4),
            "rotation":prop.pose.quarter_turns%4,"weight":weight}


def snap(room,coordinate,axis):
    cell=round((coordinate+1)/o.tile_pitch(room))
    return o._axis_position(room,cell,axis)


def from_item(room, spec):
    xy = spec["x"],spec["y"]
    if spec["weight"] < WEIGHT_FIXED:
        xy = tuple(snap(room,value,axis) for axis,value in enumerate(xy))
    prop=place_model(spec["model"],xy,spec["rotation"])
    if spec["weight"]==WEIGHT_FIXED:
        left,top,right,bottom=prop.silhouette_bounds
        x0,y0,x1,y1=o.floor_bounds(room)
        dx=max(0,x0-left)-max(0,right-x1)
        dy=max(0,y0-top)-max(0,bottom-y1)
        # Older editor drags rounded the item centre to hundredths.
        if 0<max(abs(dx),abs(dy))<=.025:
            prop=place_model(spec["model"],(xy[0]+dx,xy[1]+dy),spec["rotation"])
    return prop



def fits_floor(room,bounds,tolerance=.001):
    x0,y0,x1,y1=o.floor_bounds(room)
    a,b,c,d=bounds
    return a>=x0-tolerance and b>=y0-tolerance and c<=x1+tolerance and d<=y1+tolerance


def cropped(room,spec):
    return not fits_floor(room,from_item(room,spec).silhouette_bounds)


def pistol_bounds():
    dx,dy=o.pistol_offset()
    left,top,right,bottom=PISTOL_TABLE
    return left+dx,top+dy,right+dx,bottom+dy

def default_look(room):
    district = rooms.ROOM_DISTRICTS[room]
    if room<3:
        return "Oak boards",("Green paneling","Slate paneling","Blue paneling")[room]
    kind = v.room_kind(room)
    if kind in v.OPEN_AIR or rooms.ROOMS[room][0] in v.OPEN_ROOMS:
        return ("Pier decking" if kind=="dock" else "Grass" if kind in {"grave","garden","fountain"}
                else "Street paving"),"Open air"
    floor = ("Ceramic tile" if district in {"St. Mary's Hospital","Bank","City hall","Courthouse","Police station"}
             else "Concrete slabs" if district in {"Factory","Warehouse district","Riverton Post","Docks"} else "Oak boards")
    return floor,tuple(WALLS)[(rooms.SCENES.index(district)+rooms.ROOM_VARIANTS[room])%5]


def template():
    """Turn the original 100 rooms and all their placements into editable data."""
    result = []
    handwritten = (
        ("bookcase","cabinet","sofa"),
        ("bookcase","bookcase","bookcase","cabinet","cabinet","sorting table"),
        ("switchboard","switchboard","cabinet","sorting table"),
    )
    # Establish exterior flags before positioning, so both sides of a door
    # agree on its width in the template and in the compiled game.
    looks = [default_look(room) for room in range(len(rooms.ROOMS))]
    for i,(name, links,_,_) in enumerate(rooms.ROOMS):
        floor,wall = looks[i]
        result.append({"id":i,"name":name,"district":rooms.ROOM_DISTRICTS[i],"variant":rooms.ROOM_VARIANTS[i],
                       "floor":floor,"wall":wall,"doors":[n if n>=0 else None for n in links],"items":[]})
    old = rooms.ROOM_SPECS[:]
    rooms.ROOM_SPECS[:] = result
    try:
        for i,entry in enumerate(result):
            if i<3:
                props = list(zip(handwritten[i],o.ROOM_FURNITURE[i]))
                if i==0:
                    props.extend((("office desk",o.Furniture(o._desk,(o.DESKTOP,))),
                                  ("lamp",v.place("lamp",o.LAMP_CENTRE,0))))
            else:
                props,_ = v.layout(i,doors(i))
            entry["items"] = [item(name,prop) for name,prop in props]
            # Give a few fitting lightweight props an initial pushable weight.
            room_items = entry["items"]
            for spec in room_items:
                if spec["model"] not in {"crate","stool","luggage","bin","barrel"}:
                    continue
                test = {**spec,"weight":2 if spec["model"] in {"crate","luggage","stool"} else 5}
                if valid_movable(i, test, [other for other in room_items if other is not spec]):
                    spec.update(test)
                    break
            if i==0:
                crate={"model":"crate","x":3,"y":6,"rotation":0,"weight":1}
                if valid_movable(i,crate,room_items):
                    room_items.append(crate)
    finally:
        rooms.ROOM_SPECS[:] = old
    return {"version":1,"rooms":result}


def _paint_floor(draw, floor, room):
    if floor == "Pier decking":
        v._pier_floor(draw)
    elif floor in {"Grass","Street paving"}:
        v._street_floor(draw,"garden" if floor=="Grass" else "street",room)
    else:
        v._interior_floor(draw,{"Oak boards":"","Ceramic tile":"Bank","Concrete slabs":"Factory"}[floor],room)


def overlap(a,b,gap=0):
    x0,y0,x1,y1=a
    u0,v0,u1,v1=b
    return x0<u1+gap and x1>u0-gap and y0<v1+gap and y1>v0-gap


def valid_movable(room, spec, others):
    props = [from_item(room,other) for other in others]
    fixed = (*doors(room), *((pistol_bounds(),) if room==0 else ()),
             *(shape for obj in props for shape in obj.collision_bounds))
    prop = from_item(room,spec)
    a = prop.collision_box
    if (not fits_floor(room,prop.silhouette_bounds) or not fits_floor(room,a)
            or any(overlap(a,b,.03) for b in fixed)):
        return False
    required = span_needed(room)
    mask = o.room_barriers(room,(*fixed,*prop.collision_bounds))
    return required <= v.reachable(room,mask,o.spawn_tile() if room==0 else None)


def render(room,spec=None,with_movable=False):
    with o.projecting(room):
        return _render(room,spec,with_movable)


def _render(room,spec,with_movable):
    spec = rooms.ROOM_SPECS[room] if spec is None else spec
    if spec is None:
        raise ValueError("Room design is missing.")
    image,depth,posts = _room_shell(room,spec)
    edited=override(f'room/{spec["id"]}',image.size)
    if edited is not None:
        image.alpha_composite(edited)
    draw=ImageDraw.Draw(image)
    open_air = spec["wall"]=="Open air"
    return _render_contents(room,spec,with_movable,image,depth,posts,draw,open_air)


def room_shell(room):
    spec=rooms.ROOM_SPECS[room]
    with o.projecting(room):
        image,_,_=_room_shell(room,spec)
    return artwork(f'room/{spec["id"]}',image)


def _room_shell(room,spec):
    image = Image.new("RGBA",(WIDTH,FLOOR_HEIGHT),o.ROOM_BACKDROP)
    depth = Image.new("L",(WIDTH,HEIGHT))
    draw = ImageDraw.Draw(image)
    open_air = spec["wall"]=="Open air"
    if open_air:
        v._exterior_sky(draw,1934+room,spec["floor"]=="Pier decking")
    # Paint the full texture at fixed scale, then mask away excess rows
    # and columns. The texture and its seams never get resampled to fit.
    texture=Image.new("RGBA",image.size)
    floor_draw=ImageDraw.Draw(texture)
    _paint_floor(floor_draw,spec["floor"],room)
    if room==0 and not open_air and spec["floor"]=="Oak boards":
        o._rug(floor_draw)
    left,top,right,bottom=o.floor_bounds(room)
    mask=Image.new("L",image.size)
    ImageDraw.Draw(mask).polygon([o.point(x,y) for x,y in
                                 ((left,top),(right,top),(right,bottom),(left,bottom))],fill=255)
    image.paste(texture,(0,0),mask)
    if spec["wall"]==HOUSE_WALL:
        o._house_walls(draw)
        v._window(draw,room,exterior=True)
    elif not open_air:
        o._walls(draw,WALLS[spec["wall"]])
        if room==0:
            # The case board and rug are part of the office set.
            if not o._wall_details(draw):
                v._window(draw,room)
        else:
            v._window(draw,room)
    posts = o._draw_doorways(room,image,depth,False,freestanding=open_air)
    o._draw_doorways(room,image,depth,True,freestanding=open_air,floors_only=True)
    return image,depth,posts


def _render_contents(room,spec,with_movable,image,depth,posts,draw,open_air):
    plans = [(from_item(room,entry),entry) for entry in spec["items"]]
    fixed = [] 
    movable = []
    paint = []
    for prop,entry in plans:
        if not fits_floor(room,prop.silhouette_bounds):
            continue
        if entry["weight"]==WEIGHT_FIXED:
            fixed.extend(prop.collision_bounds)
            paint.append((prop.draw,prop.silhouette_bounds))
        else:
            movable.append((prop,entry))
            if with_movable:
                paint.append((prop.draw,prop.silhouette_bounds))
    if room==0:
        table=pistol_bounds()
        offset=o.pistol_offset()
        def pistol_table(draw,depth):
            o._round_table(draw,depth,offset)
        paint.append((pistol_table,table))
        fixed.append(table)
    for renderer,bounds in sorted(paint,key=lambda entry:o.point(*entry[1][2:])[1]):
        o._draw_furniture(image,depth,renderer,bounds)
    frame=Image.new("RGBA",image.size)
    posts.extend(o._draw_doorways(room,frame,depth,True,freestanding=open_air,frame_only=True))
    image.alpha_composite(artwork(f'front doors/{spec["id"]}',frame))
    pickup = None
    if room==0:
        table_x,table_y=(value+delta for value,delta in zip(o.TABLE_CENTRE,offset))
        x,y=o.point(table_x,table_y,12)
        left,top=x-10,y-5
        pickup=(left,top,image.convert("RGB").crop((left,top,left+20,top+13)))
        pistol=pistol_art()
        image.alpha_composite(pistol,(left,top))
        depth.paste(o.point(table_x,table_y+.48)[1],(left,top,left+20,top+13),pistol.getchannel("A"))
    elif room>=3:
        v._room_sign(draw,spec["name"].upper())
    fixed.extend(posts)
    return image.convert("RGB"),depth,pickup,tuple(fixed),movable


def door_art(room):
    spec=rooms.ROOM_SPECS[room]
    layer=Image.new("RGBA",(WIDTH,FLOOR_HEIGHT))
    depth=Image.new("L",(WIDTH,HEIGHT))
    with o.projecting(room):
        o._draw_doorways(room,layer,depth,True,freestanding=spec["wall"]=="Open air",frame_only=True)
    return artwork(f'front doors/{spec["id"]}',layer)


@lru_cache(maxsize=2)
def compiled(room):
    return render(room)


@lru_cache(maxsize=256)
def thumbnail(name, rotation=0):
    image=model_sprite(name,rotation)
    bounds=image.getbbox()
    sprite=image.crop(bounds) if bounds else image
    sprite.thumbnail((108,80),Image.Resampling.NEAREST)
    return sprite
