"""Generate L.A. PI Story's original indexed Layer 2 artwork and room data."""
from pathlib import Path
import json
from zlib import crc32
from random import Random

from PIL import Image, ImageChops, ImageDraw, ImageOps

BUILD = Path("build")

from scenes import background, coordinates, map_image, marker, position, room_geometry
from typography import font, bitmap_text
from evidence import graphic, LOCKS
from office import WALK_STEPS, draw_hud, nearest_indices, office_images, office_palette, pistol_tile, spawn_tile
from rooms import ART, CASE, EVIDENCE, EVIDENCE_BY_ROOM, EVIDENCE_TILES, ROOMS, ROOM_DISTRICTS, ROOM_SPECS, SCENES, GRID_STRIDE, boundary_tile, dimensions, exit_span, story_tile
from wide import WIDTH, HEIGHT, column_bytes
from guidance import route_table, write_guidance
from investigation import write_case
from cast import APPEARANCES, FIGURES, patrol_metadata
from design import HOUSE_WALL, ammo_icon, compiled
from pushables import blocked_floor, pack, validate_design
from detective import SPRITE_SIZE, detective_frames, indexed_sprite, sprite_palette
from motion import FELONS, cast_frames, defeat_frames, player_frames
from pixel_assets import artwork

BG = "#211b25"
WHITE = "#e0f1fb"
DIM = "#98b3c8"
GOLD = "#ffdf85"
DOORS = [(8, 4), (0, 4), (4, 8), (4, 0)]
NAMES = ["R", "L", "D", "U"]


def rgb8(color):
    rgb = bytes.fromhex(color[1:])
    return (rgb[0] & 224) | ((rgb[1] & 224) >> 3) | (rgb[2] >> 6)


def expand_colour(code):
    return ((code >> 5) * 255 // 7, (code >> 2 & 7) * 255 // 7, (code & 3) * 85)


def layer_bytes(image):
    pixels = image.tobytes()
    return bytes((r & 224) | ((g & 224) >> 3) | (b >> 6)
                 for r, g, b in zip(pixels[::3], pixels[1::3], pixels[2::3]))


def save(image, name):
    (BUILD / name).write_bytes(layer_bytes(image))


def label(draw, xy, text, fill=WHITE, size=10):
    draw.text(xy, text, font=font(size), fill=fill)


def backdrop(seed):
    image = Image.new("RGB", (256, 192), BG)
    draw = ImageDraw.Draw(image)
    rng = Random(seed)
    for _ in range(130):
        x, y = rng.randrange(256), rng.randrange(32, 157)
        colour = rng.choice(("#292132", "#302a3e", "#33344a"))
        draw.line((x, y, x-1, y+3), fill=colour)
    return image, draw


def card(title, subtitle, lines):
    image, draw = backdrop(73)
    for i in range(4):
        draw.line([(10, 140+i*6), (94, 98+i*6), (246, 174-i*3)], fill="#294963")
    draw.rectangle((17, 29, 238, 155), fill="#3a2928", outline="#896849")
    draw.rectangle((17, 29, 238, 32), fill="#dba36c")
    title_size=next((size for size in range(23,9,-1) if draw.textlength(title,font=font(size))<200),10)
    label(draw, (29,43), title, "#ffcf91", title_size)
    label(draw, (30,75), subtitle, GOLD, 11)
    wrapped=[]
    for line in lines:
        words=line.split()
        current=""
        for word in words:
            next_line=f"{current} {word}".lstrip()
            if current and draw.textlength(next_line,font=font(10))>198:
                wrapped.append(current)
                current=word
            else:
                current=next_line
        if current:
            wrapped.append(current)
    for i,line in enumerate(wrapped):
        label(draw,(30,98+i*13),line,WHITE,10)
    return image


HEAD = b"LAPC"
CLUE_CARD_WIDTH, CLUE_CARD_HEIGHT = 300, 56
CLUE_CARD_OFFSET = 4864

def layout_tag(specs):
    return crc32(json.dumps((specs,EVIDENCE,CASE),sort_keys=True).encode("utf-8"))&0xffff


DATA_REVISION = b"notebook spent evidence, exterior brick palette"
LAYOUT_TAG = layout_tag(ROOM_SPECS) ^ (crc32(DATA_REVISION+json.dumps(ART,sort_keys=True).encode())&0xffff)
SAVE_LAYOUT_TAG = layout_tag([{k:v for k,v in room.items() if k!="ammo"} for room in ROOM_SPECS])
AMMO_OFFSET = 7040
NOTEBOOK_SHADE_OFFSET = 3072
NOTEBOOK_GREYS = (0x6d,0x92)
PAGE = 8192
def clue_rect(index):
    x,y=position(index,*EVIDENCE_TILES[index])
    return (x-12, y-21, x+12, y+3)


def clue_card(note, heading="CLUE FILED"):
    card=Image.new("L",(CLUE_CARD_WIDTH,CLUE_CARD_HEIGHT))
    draw=ImageDraw.Draw(card)
    draw.rectangle((0,0,card.width-1,card.height-1),outline=255)
    draw.text((10,4),heading,font=font(12),fill=255)
    for size in range(17,11,-1):
        body=font(size)
        lines=[]
        remainder=" ".join(note.split())
        while draw.textlength(remainder,font=body)>card.width-20:
            split=next(i for i in range(1,len(remainder)+1)
                       if draw.textlength(remainder[:i],font=body)>card.width-20)-1
            boundary=remainder.rfind(" ",0,split+1)
            if boundary>0:
                split=boundary
            lines.append(remainder[:split])
            remainder=remainder[split:].lstrip()
        if remainder:
            lines.append(remainder)
        if len(lines)<=2:
            break
    for i,line in enumerate(lines):
        draw.text((10,19+i*17),line,font=body,fill=255)
    return column_bytes(card.point(lambda level:255 if level>=115 else 0,"1"))


def add_record(output, image, sprite_indices, depth=None, sprite_colours=None, room_index=None,
               blocked=(), patrol=None, empty=None, routes=None, evidence_page=False):
    if image.size != (WIDTH, HEIGHT):
        image = image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    ammo_patch=None
    if room_index is not None and ROOM_SPECS[room_index].get("ammo") is not None:
        tx,ty=ROOM_SPECS[room_index]["ammo"]
        x,y=position(room_index,tx,ty)
        x,y=x-7,y-12
        ammo_patch=(tx|ty<<4,x,y,image.crop((x,y,x+14,y+12)))
        icon=ammo_icon()
        image.paste(icon,(x,y),icon)
    house_exterior = room_index is not None and ROOM_SPECS[room_index]["wall"] == HOUSE_WALL
    table, indexed = office_palette(image, sprite_indices, sprite_colours, house_exterior=house_exterior)
    if evidence_page:
        for shade,index in enumerate(NOTEBOOK_GREYS,3):
            table[index]=(shade,shade,shade)
    palette = bytes(value for r,g,b in table for value in ((r<<5 | g<<2 | b>>1), b&1))
    mask = column_bytes(depth) if depth else b""
    indexed_image=Image.frombytes("L",image.size,indexed)
    output.write(column_bytes(indexed_image))
    output.write(mask.ljust(10*PAGE, b"\0"))
    metadata = bytearray(PAGE-len(palette))
    metadata[508:510] = LAYOUT_TAG.to_bytes(2,"little")
    if evidence_page:
        shade_map=[]
        for i,(r,g,b) in enumerate(table):
            brightness=(2*r+3*g+b)//6
            shade_map.append(i if i in NOTEBOOK_GREYS or brightness<3
                             else NOTEBOOK_GREYS[min(brightness-3,1)])
        metadata[NOTEBOOK_SHADE_OFFSET:NOTEBOOK_SHADE_OFFSET+256]=bytes(shade_map)
    if ammo_patch is not None:
        packed,x,y,patch=ammo_patch
        metadata[AMMO_OFFSET:AMMO_OFFSET+4]=(packed+1,x&255,x>>8,y)
        metadata[AMMO_OFFSET+4:AMMO_OFFSET+172]=column_bytes(
            Image.frombytes("L",patch.size,nearest_indices(patch,table)))
    if room_index is not None:
        cols,rows=dimensions(room_index)
        for y in range(rows):
            for x in range(cols):
                px, py = position(room_index,x,y)
                assert 17 <= px <= WIDTH-17 and 52 <= py < HEIGHT-2
                offset = 3*(y*GRID_STRIDE+x)
                metadata[offset:offset+3] = (px&255, px>>8, py)
        metadata[503:505] = (255,255)
        clue = EVIDENCE_BY_ROOM.get(room_index)
        if clue is not None:
            left,top,_,_=clue_rect(room_index)
            metadata[432:435]=(left&255,left>>8,top)
            x,y=EVIDENCE_TILES[room_index]
            metadata[503:505]=(x|y<<4,clue["id"])
            rect=clue_rect(room_index)
            patch=indexed_image.crop(rect)
            changed=ImageChops.difference(image.crop(rect),empty)
            mask=changed.convert("L").point(lambda value:255 if value else 0)
            patch.paste(Image.frombytes("L",empty.size,nearest_indices(empty,table)),mask=mask)
            metadata[3840:4416]=column_bytes(patch)
            heading="CLUE FILED"
            if CASE:
                cast=ROOM_SPECS[room_index].get("actors",[])
                action=clue.get("action","inspect")
                if action=="talk":
                    heading=CASE["people"][cast[0]["person"]]["name"].upper() if cast else "WITNESS STATEMENT"
                elif action=="use":
                    heading="EVIDENCE RECORDED"
            panel=clue_card(clue["note"],heading)
            metadata[CLUE_CARD_OFFSET:CLUE_CARD_OFFSET+len(panel)]=panel
        metadata[4736:4736+len(routes[room_index])]=bytes(routes[room_index])
        metadata[500:503]=(cols,rows,story_tile(room_index)[0]|story_tile(room_index)[1]<<4)
        for direction,dest in enumerate(ROOMS[room_index][1]):
            offset=448+5*direction
            if dest<0:
                metadata[offset]=255
                continue
            opening=exit_span(room_index,direction)
            entry=exit_span(dest,direction^1)
            edge=boundary_tile(dest,direction^1,entry.start)[0 if direction<2 else 1]
            metadata[offset:offset+5]=(dest,opening.start,len(opening),entry.start,edge)
        # Both possible L-shaped paths must be open for a diagonal step.
        for y in range(rows):
            for x in range(cols):
                mask=blocked.get((x,y),0)
                for direction,(dx,dy) in enumerate(WALK_STEPS[4:],4):
                    sx,sy=x-dx,y-dy
                    xbit=1 if dx>0 else 2
                    ybit=4 if dy>0 else 8
                    if not (0<=sx<cols and 0<=sy<rows) or (
                        mask & (xbit|ybit) or blocked.get((x,sy),0)&xbit
                        or blocked.get((sx,y),0)&ybit
                    ):
                        mask |= 1<<direction
                metadata[512+y*GRID_STRIDE+x] = mask
    if patrol is not None:
        descriptors, tracks = patrol
        metadata[768:776] = descriptors
        metadata[784:784+len(tracks)] = tracks
    graphics = bytes(PAGE)
    if room_index is not None:
        prop_meta,graphics = pack(room_index,table)
        metadata[3328:3328+len(prop_meta)] = prop_meta
    output.write((palette+metadata).ljust(PAGE,b"\0"))
    output.write(graphics)
    return table


def pier_preview(image, room):
    title = ROOMS[room][0]
    destination = ROOMS[room][1][1]
    if title not in {"Pier lookout","Docks","Ferry ramp"} or destination<0:
        return
    preview = background(destination).resize((83,54), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(image)
    draw.rectangle((3,20,91,87),fill="#201d29",outline="#8b7658")
    image.paste(preview,(6,31))
    label(draw,(7,20),f"NW  {ROOMS[destination][0]}"[:17],GOLD,8)


def room_hud(i):
    name, exits, _, _ = ROOMS[i]
    image = Image.new("RGB", (WIDTH,HEIGHT))
    objective = {
        0: "Take the pistol by the side table.",
        5: "Return with Nora and the evidence.",
    }.get(i, "M opens the city map.")
    directions = ["SE", "NW", "SW", "NE"]
    links = [f"{directions[k]}: {ROOMS[j][0]}" for k,j in enumerate(exits) if j >= 0]
    draw_hud(image, name, links, objective, investigation=bool(CASE))
    hud=image.crop((0,208,WIDTH,HEIGHT))
    return artwork(f'hud/{ROOM_SPECS[i]["id"]}',hud)


def room_image(i, depth):
    image = Image.new("RGB", (WIDTH,HEIGHT))
    image.paste(background(i))
    image.paste(room_hud(i),(0,208))
    draw = ImageDraw.Draw(image)
    pier_preview(image,i)
    if i == 5 and not CASE:
        x,y = position(i,*story_tile(i))
        marker(draw,x,y)
    empty_clue = None
    if i in EVIDENCE_BY_ROOM:
        rect = clue_rect(i)
        empty_clue = image.crop(rect)
        icon = graphic(EVIDENCE_BY_ROOM[i]["icon"])
        alpha = icon.getchannel("A")
        if depth is not None:
            _,foot = position(i,*EVIDENCE_TILES[i])
            mask = depth.crop(rect)
            alpha.putdata([a if z <= foot else 0 for a,z in zip(alpha.getdata(),mask.getdata())])
        image.paste(icon,rect[:2],alpha)
    return image, empty_clue


def title_screen():
    source=Image.open(Path(__file__).with_name("title-poster.png")).convert("RGB")
    image=ImageOps.fit(source,(WIDTH,HEIGHT),Image.Resampling.LANCZOS,centering=(.5,.30))
    overlay=Image.new("RGBA",image.size)
    draw=ImageDraw.Draw(overlay)
    for y in range(104):
        draw.line((0,y,WIDTH,y),fill=(20,13,19,max(0,225-2*y)))
    image.paste(overlay,(0,0),overlay)
    draw=ImageDraw.Draw(image)
    draw.text((WIDTH//2,37),"Movie",font=font(69,"Serif-BoldItalic"),anchor="mm",
              fill="#ffdc99",stroke_width=1,stroke_fill="#422632")
    draw.text((WIDTH//2,79),CASE.get("title","L.A. P.I. Story"),font=font(18),anchor="mm",
              fill="#fff1cb",stroke_width=1,stroke_fill="#422632")
    draw.rectangle((0,226,319,255),fill="#1b1520")
    draw.text((160,230),"SPACE OR FIRE TO START    0 TO REBIND KEYS",font=font(10),anchor="mt",fill="#ffdf9f")
    draw.text((160,243),"L TO LOAD A SAVED CASE" if CASE else "Q / A / O / P TO WALK    COMBINE TWO TO TURN",font=font(9),anchor="mt",fill="#e2f1f7")
    return image


def case_screens():
    names={row["id"]:row["name"] for row in ROOM_SPECS}
    pages=(len(EVIDENCE)+7)//8
    for page in range(pages):
        notebook=Image.new("RGB",(WIDTH,HEIGHT),"#211a26")
        draw=ImageDraw.Draw(notebook)
        draw.rectangle((20,27,300,230),fill="#382820",outline="#c6a272")
        label(draw,(34,34),f"{CASE.get('title','The Voss Case').upper()}   {page+1}/{pages}",GOLD,17)
        label(draw,(36,56),"EVIDENCE",GOLD,10)
        label(draw,(194,56),"CATEGORY / GREY: USED" if CASE else "LAST KNOWN ROOM",GOLD,9)
        for offset,clue in enumerate(EVIDENCE[page*8:page*8+8]):
            y=72+17*offset
            draw.rectangle((36,y+2,43,y+8),outline="#ad937b")
            label(draw,(52,y),bitmap_text(clue["name"],25),WHITE,11)
            if CASE:
                code=clue.get("code",f"C{clue['id']+1:03}")
                detail=f"{code} {clue.get('category','Evidence')}"
            else:
                detail=names.get(clue["room"],"Unplaced")
            label(draw,(194,y),bitmap_text(detail,19),"#f8c897",10)
        if CASE:
            label(draw,(26,217),"Q/A Move  O/P Pages  Space Select  Enter Match  C Close",GOLD,9)
        else:
            label(draw,(33,218),"O / P turns pages     C or Action closes",GOLD,11)
        yield notebook
    if CASE:
        recipes=CASE["deductions"]
        for start in range(0,len(recipes),8):
            notebook=Image.new("RGB",(WIDTH,HEIGHT),"#211a26")
            draw=ImageDraw.Draw(notebook)
            draw.rectangle((20,27,300,230),fill="#382820",outline="#c6a272")
            label(draw,(34,34),"CONFIRMED DEDUCTIONS",GOLD,18)
            label(draw,(34,56),"THEORY / RESULT",GOLD,10)
            for offset,recipe in enumerate(recipes[start:start+8]):
                y=72+17*offset
                draw.rectangle((36,y+2,43,y+8),outline="#ad937b")
                label(draw,(52,y),bitmap_text(recipe["name"],39),WHITE,11)
            label(draw,(26,217),"Q/A Move  O/P Pages  Enter Review  C Close",GOLD,10)
            yield notebook


def pack_characters(groups, colours):
    available=iter((18,20,21,22,23,40,41,43,44,45,46,47,81,*[n for n in range(82,112) if n not in (94,95)]))
    page=next(available)
    banks={page:bytearray()}
    cache={}
    indexes=[]
    for group in groups:
        lookup=[]
        for poses in group:
            for pose in poses:
                image=indexed_sprite(pose,colours)
                x0,y0,x1,y1=image.getbbox() or (0,0,1,1)
                crop=image.crop((x0,y0,x1,y1))
                pixels=column_bytes(crop)
                key=(crop.size,pixels)
                if key not in cache:
                    page=next((bank for bank,data in banks.items() if len(data)+len(pixels)<=PAGE),None)
                    if page is None:
                        page=next(available)
                        banks[page]=bytearray()
                    cache[key]=(page,len(banks[page])+0xc000)
                    banks[page].extend(pixels)
                bank,address=cache[key]
                lookup.append((bank,address&255,address>>8,crop.width,crop.height,
                               x0-pose.width//2,y0+2-pose.height))
        indexes.append(lookup)
    files=[]
    for bank,data in banks.items():
        name=f"sprites{bank}.bin"
        (BUILD/name).write_bytes(data)
        files.append((bank,name))
    return indexes,files


def screen_catalogue():
    screens = [
        title_screen(),
        card("KEY SETUP", "Press one key per action", [
            "Choose a different key each time.",
            "0, C and M are reserved."
        ]),
        card("CASE CLOSED", "Evidence secured", [
            "Nora is safe. Voss's racket is exposed.",
            "Press Action to start a new case."
        ]), *case_screens(), *(map_image(i) for i in range(1 if CASE else 3)),
    ]
    ending_offset=len(screens)
    if CASE:
        endings=CASE["endings"]
        screens.extend(card(title,"INVESTIGATION REPORT",[note])
                       for title,note in endings)
        screens.append(card("THE FINAL CHOICE","Spade's living room",[
            "1 Report Brigid     2 Accuse Wilmer",
            "3 Let Brigid leave  4 Accept the money",
            "9 Return to the room",
        ]))
    names=["Title", "Key setup", "Case closed"]
    names.extend(f"Notebook {i+1}" for i,_ in enumerate(case_screens()))
    names.extend(["Room map"] if CASE else ["Atlas 1","Atlas 2","Atlas 3"])
    if CASE:
        names.extend(f"Ending {i+1}" for i,_ in enumerate(CASE["endings"]))
        names.append("Final choice")
    return names,screens,ending_offset


def screen_art():
    names,screens,ending_offset=screen_catalogue()
    return [artwork(f"screen/{name}",screen) for name,screen in zip(names,screens)],ending_offset


def actor_art(group):
    factory={"Detective":lambda:player_frames(detective_frames()),"Cast":cast_frames,"Defeat":defeat_frames}[group]
    return [tuple(artwork(f"actor/{group}/{i}/{j}",pose) for j,pose in enumerate(poses))
            for i,poses in enumerate(factory())]


def main():
    BUILD.mkdir(exist_ok=True)
    validate_design()
    prompts = bytearray()
    for action in ("RIGHT   /   southeast", "LEFT   /   northwest",
                   "DOWN   /   southwest", "UP   /   northeast", "ACTION"):
        prompt = Image.new("RGB", (110, 14), "#3a2928")
        label(ImageDraw.Draw(prompt), (0, 0), action, GOLD, 10)
        prompts.extend(column_bytes(Image.frombytes("L", prompt.size, layer_bytes(prompt))))
    frames = actor_art("Detective")
    cast = actor_art("Cast")
    fallen = actor_art("Defeat")
    reserved = set(prompts) | {0,0x1c,0xe8,0xf6,0xfa,*NOTEBOOK_GREYS}
    colours = sprite_palette((*frames,*cast,*fallen),reserved)
    sprite_indices = reserved | set(colours)
    (player_lookup,cast_lookup,fallen_lookup),sprite_pages=pack_characters((frames,cast,fallen),colours)
    appearances = [name for performers in APPEARANCES.values() for name,*_ in performers]
    assert 5*sum(name in FELONS for name in appearances)==len(appearances)
    (BUILD / "prompts.bin").write_bytes(prompts)

    screens,ending_offset=screen_art()
    routes = route_table()
    with (BUILD / "ROOMS.DAT").open("wb") as output:
        output.write(HEAD)
        for i, _ in enumerate(ROOMS):
            blocked, depth = room_geometry(i)
            _,_,_,fixed,movables = compiled(i)
            patrol = patrol_metadata(i,blocked_floor(i,fixed,movables),FELONS)
            image, empty = room_image(i,depth)
            table = add_record(output,image,sprite_indices,depth,colours,i,blocked,patrol,empty,routes)
            if i == 0:
                shelf_x,shelf_y,shelf = compiled(0)[2]
                (BUILD / "shelf.bin").write_bytes(column_bytes(Image.frombytes("L", shelf.size, nearest_indices(shelf, table))))
                sprite = frames[0][0]
                x,y = position(0,*spawn_tile())
                image.paste(sprite, (x-SPRITE_SIZE[0]//2,y-SPRITE_SIZE[1]+2), sprite.getchannel("A"))
                image.resize((960,768),Image.Resampling.NEAREST).save("preview.png")
        for i,image in enumerate(screens):
            add_record(output,image,sprite_indices,sprite_colours=colours,
                       evidence_page=bool(CASE) and 3<=i<3+(len(EVIDENCE)+7)//8)

    with (BUILD / "map_names.bin").open("wb") as output:
        for area in SCENES:
            mask = Image.new("1", (144,8))
            ImageDraw.Draw(mask).text((0,-1), area.upper(), font=font(8), fill=1)
            output.write(column_bytes(mask))

    missing = card("ROOM DATA", "The artwork file could not be loaded.", [
        "Put ROOMS.DAT alongside LA-PI-Story.nex.",
        "Use both files from the same build.",
        "Then reload the game."
    ]).resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    (BUILD / "error.bin").write_bytes(column_bytes(Image.frombytes("L", missing.size, layer_bytes(missing))))
    with (BUILD / "design-constants.inc").open("w") as out:
        out.write(f"ROOM_COUNT EQU {len(ROOMS)}\n")
        out.write(f"LAYOUT_TAG EQU {LAYOUT_TAG}\n")
        out.write(f"SAVE_LAYOUT_TAG EQU {SAVE_LAYOUT_TAG}\n")
        out.write(f"VOSS_ROLE EQU {FIGURES.index('Voss')}\n")
        out.write(f"REQUIRED_CLUES EQU {sum(c['required'] for c in EVIDENCE)}\n")
        pages=(len(EVIDENCE)+7)//8
        notebook_pages=pages+(len(CASE.get("deductions",[]))+7)//8
        out.write(f"NOTEBOOK_PAGES EQU {notebook_pages}\n")
        out.write(f"CASE_MODE EQU {int(bool(CASE))}\n")
        out.write(f"CASE_PAGES EQU {pages}\n")
        out.write(f"CLUE_COUNT EQU {len(EVIDENCE)}\n")
        out.write(f"CLUE_BYTES EQU {(len(EVIDENCE)+7)//8}\n")
        out.write(f"FINAL_GOAL EQU {len(EVIDENCE)+1}\n")
        out.write(f"CHAPTER_COUNT EQU {len(CASE.get('chapters',[]))}\n")
        out.write(f"DEDUCTION_COUNT EQU {len(CASE.get('deductions',[]))}\n")
        out.write(f"ENDING_SCREEN EQU {len(ROOMS)+ending_offset}\n")
        out.write(f"CHOICE_SCREEN EQU {len(ROOMS)+ending_offset+len(CASE.get('endings',[]))}\n")
        for offset,name in zip((0,1,2,3,3+notebook_pages),("TITLE_SCREEN","KEY_SCREEN","WIN_SCREEN","CASE_SCREEN","MAP_SCREEN")):
            out.write(f"{name} EQU {len(ROOMS)+offset}\n")

    with (BUILD / "rooms.inc").open("w") as out:
        for name, value in zip(("GRID_STRIDE", "SPAWN_X", "SPAWN_Y",
                                "PISTOL_X", "PISTOL_Y", "SHELF_X", "SHELF_Y"),
                               (GRID_STRIDE, *spawn_tile(), *pistol_tile(), shelf_x, shelf_y)):
            out.write(f"{name} EQU {value}\n")
        for name,lookup in (("player_art",player_lookup),("cast_art",cast_lookup),("fallen_art",fallen_lookup)):
            out.write(f"{name}:\n")
            for descriptor in lookup:
                out.write("    db " + ",".join(map(str,descriptor)) + "\n")
        for label_name, rows in (
            ("clue_rules", [[int(c["required"]) | LOCKS.index(c["lock"])<<1 for c in EVIDENCE]]),
            ("map_areas", [[SCENES.index(area) for area in ROOM_DISTRICTS]]),
        ):
            out.write(f"{label_name}:\n")
            for row in rows:
                out.write("    db " + ",".join(map(str, row)) + "\n")
        if CASE:
            write_case(out,CASE,ROOM_SPECS,EVIDENCE)
        out.write("map_coords:\n")
        for i in range(len(ROOMS)):
            for x, y in coordinates(i):
                out.write(f"    dw {x}\n    db {y}\n")
    write_guidance(BUILD)
    from sound import write_theme
    write_theme(BUILD)
    with (BUILD / "assets.inc").open("w") as out:
        for page, name in ((19,"prompts.bin"),*sprite_pages):
            out.write(f'    MMU 6, {page}, $c000\n    INCBIN "build/{name}"\n')
        out.write('    MMU 6, 42, $c000\n')
        if CASE:
            out.write("case_map_exits:\n")
            for _,links,_,_ in ROOMS:
                out.write("    db "+",".join(str(i if i>=0 else len(ROOMS)) for i in links)+"\n")
            out.write("case_map_names:\n")
            for i in range(len(ROOMS)+1):
                out.write(f"    dw case_map_room_{i}\n")
            for i,name in enumerate([r[0] for r in ROOMS]+["No exit"]):
                encoded=bitmap_text(name,34).encode("ascii")+b"\0"
                out.write(f"case_map_room_{i}: db "+",".join(map(str,encoded))+"\n")
        else:
            out.write('    INCBIN "build/map_names.bin"\n')
        out.write('    MMU 6, 80, $c000\n    INCLUDE "build/guidance.inc"\n')
        for strip in range(5):
            out.write(f'    MMU 6 7, {70+2*strip}, $c000\n')
            out.write(f'    INCBIN "build/error.bin", {strip*16384}, 16384\n')


if __name__ == "__main__":
    main()
