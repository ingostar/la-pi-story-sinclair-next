"""River city itinerary transcribed from the three supplied atlas pages."""

from evidence import ICONS, LOCKS, defaults
from investigation import validate_case

# Map coordinates are the centres of named landmarks in the 1300×867 reference
# previews. A missing coordinate means the landmark has no label on that page.
LOCATIONS = {
    "P.I. office": ((292, 414), (154, 564), (497, 500)),
    "Brass Anchor": (None, None, (246, 432)),
    "Brass Lantern": ((568, 357), (912, 369), None),
    "Blue Note": ((1014, 379), (344, 366), (485, 287)),
    "The Lounge": ((779, 491), (1140, 399), (809, 475)),
    "Docks": ((275, 184), (1117, 247), (125, 267)),
    "Factory": ((550, 140), (916, 137), None),
    "Cemetery": ((826, 93), (401, 96), (846, 98)),
    "Mansion": ((1128, 167), None, (1222, 126)),
    "Theatre": ((745, 298), None, (905, 327)),
    "Alleys": ((1145, 508), (827, 527), (1232, 524)),
    "Apartment": ((235, 595), None, None),
    "Police station": ((502, 651), (620, 552), (1078, 422)),
    "City hall": ((747, 723), None, (816, 231)),
    "Riverside park": ((1103, 752), (155, 212), (463, 691)),
    "Grand Hotel": (None, (617, 225), (675, 383)),
    "Bank": (None, (410, 644), None),
    "Courthouse": (None, (767, 675), None),
    "Warehouse district": (None, (1137, 620), (433, 140)),
    "St. Mary's Hospital": (None, None, (1202, 257)),
    "Riverton Post": (None, None, (974, 553)),
    "Chinatown": (None, None, (130, 599)),
}
# Atlas panel 0 and 1 are independent supplied artworks.
LEGACY_LOCATIONS = dict(LOCATIONS)
SCENES = list(LOCATIONS)
CASE = {}
ART = {}
DISTRICT_ROOMS = {
    "P.I. office": "Building stair|Night porter|Office landing|Back passage",
    "Brass Anchor": "Brass Anchor|Private booth|Anchor cloakroom|Anchor cellar",
    "Brass Lantern": "Brass Lantern|Public bar|Bottle store|Lantern kitchen",
    "Blue Note": "Blue Note piano club|Bandstand|Blue Note office|Green room",
    "The Lounge": "The Lounge|Red salon|Card room|Lounge corridor",
    "Docks": "Docks|Pier lookout|Customs desk|Ferry ramp|Net loft",
    "Factory": "Factory|Machine floor|Foreman office|Boiler room",
    "Cemetery": "Cemetery|Iron gates|Chapel walk|Caretaker shed",
    "Mansion": "Mansion|Grand stair|Picture gallery|East terrace",
    "Theatre": "Theatre|Box office|Orchestra pit|Costume room|Projection booth",
    "Alleys": "Alleys|Coal passage|Fire escape|Blind court",
    "Apartment": "Apartment|Front parlour|Boarding room|Landlady kitchen",
    "Police station": "Police station|Booking desk|Holding cells|Watch room",
    "City hall": "City hall|Permit counter|Council chamber|Survey room",
    "Riverside park": "Riverside park|Bandstand walk|Gazebo|Fountain terrace",
    "Grand Hotel": "Grand Hotel|Bell desk|Palm court|Room 104|Service lift",
    "Bank": "Bank|Teller gallery|Manager office|Deposit hall",
    "Courthouse": "Courthouse|Clerk desk|Courtroom|Juror hall",
    "Warehouse district": "Warehouse district|Packing floor|Dispatch office|Locker 17|Crate yard",
    "St. Mary's Hospital": "St. Mary's Hospital|Receiving ward|Nurses station|Night pharmacy",
    "Riverton Post": "Riverton Post|City desk|Photo lab|Print floor|Copy room",
    "Chinatown": "Chinatown|Lantern court|Herbalist shop|Tea house|Night market",
}

ROOMS = []
ROOM_DISTRICTS = []
ROOM_VARIANTS = []


def room(name, location, variant=0):
    i = len(ROOMS)
    ROOMS.append((name, [-1] * 4, 0, []))
    ROOM_DISTRICTS.append(location)
    ROOM_VARIANTS.append(variant)
    return i


def connect(a, direction, b):
    assert ROOMS[a][1][direction] == ROOMS[b][1][direction ^ 1] == -1
    ROOMS[a][1][direction] = b
    ROOMS[b][1][direction ^ 1] = a


# The first six IDs retain the case's original entry points.
room("Detective office", "P.I. office")
room("Records room", "Police station", 2)
room("Switchboard", "P.I. office", 2)
room("Press archive", "Riverton Post", 2)
room("Voss's strongroom", "Mansion", 3)
room("Street entrance", "P.I. office", 1)
connect(0, 0, 2)
connect(0, 3, 1)
connect(1, 0, 3)
connect(2, 3, 3)
connect(2, 0, 4)
connect(3, 0, 5)
connect(4, 3, 5)

previous = 5
landmarks = {}
for district, names in DISTRICT_ROOMS.items():
    start = len(ROOMS)
    names = names.split("|")
    landmarks[district] = start
    for i, name in enumerate(names):
        room(name, district, i+(district == "P.I. office"))
    connect(previous, 0, start)
    connect(start, 0, start+1)
    connect(start, 2, start+2)
    connect(start+2, 0, start+3)
    connect(start+1, 2, start+3)
    if len(names) == 5:
        connect(start+1, 0, start+4)
    previous = start+3

# Cross-town shortcuts make civic, river and entertainment venues interconnect.
connect(5, 3, landmarks["Chinatown"]+2)
connect(landmarks["Brass Anchor"], 3, landmarks["Docks"]+2)
connect(landmarks["Mansion"], 3, landmarks["Grand Hotel"]+2)
connect(landmarks["Bank"], 3, landmarks["City hall"]+2)
connect(landmarks["Riverton Post"], 3, landmarks["Theatre"]+2)

# The night stairs and dock passage shorten repeat trips across the city.
connect(8, 2, 61)
connect(9, 2, 68)
connect(13, 2, 81)

OUTDOORS = {"Docks", "Cemetery", "Alleys", "Riverside park", "Chinatown"}
OUTDOOR_ROOMS = {"Street entrance", "Ferry ramp", "Crate yard", "East terrace", "Iron gates", "Chapel walk"}


def outdoors(i):
    if ROOM_SPECS[i] is not None:
        return ROOM_SPECS[i]["wall"] == "Open air"
    return ROOM_DISTRICTS[i] in OUTDOORS or ROOMS[i][0] in OUTDOOR_ROOMS


GRID_STRIDE = 11
DOOR_DELTAS = ((1,0),(-1,0),(0,1),(0,-1))
DIMENSIONS = tuple(range(5,GRID_STRIDE+1))
DOOR_STYLES = ("Auto","Normal door","Cobblestones","Deck boards","Open passage")


def door_grid(entries):
    """Place reciprocal room links on a grid, including disconnected sections."""
    by_id = {row["id"]: row for row in entries}
    positions = {}
    for origin in by_id:
        if origin in positions:
            continue
        component = {origin:(0,0)}
        occupied = {(0,0):origin}
        pending = [origin]
        for room in pending:
            x,y = component[room]
            for target,(dx,dy) in zip(by_id[room]["doors"],DOOR_DELTAS):
                if target is None:
                    continue
                cell = x+dx,y+dy
                if (target in component and component[target]!=cell
                        or cell in occupied and occupied[cell]!=target):
                    raise ValueError(f'{by_id[room]["name"]} → {by_id[target]["name"]}: '
                                     'the door conflicts with the room grid.')
                if target not in component:
                    component[target] = cell
                    occupied[cell] = target
                    pending.append(target)
        offset = (max(x for x,y in positions.values())+2-min(x for x,y in component.values())
                  if positions else 0)
        positions.update((room,(x+offset,y)) for room,(x,y) in component.items())
    return positions


def dimensions(room):
    spec = ROOM_SPECS[room]
    fallback = 11 if room==0 else 9
    return tuple(spec.get("size",(fallback,fallback))) if spec else (fallback,fallback)


def story_tile(room):
    return tuple(size//2 for size in dimensions(room))


def door_option(room, direction):
    spec = ROOM_SPECS[room]
    if spec:
        return spec.get("door_options",({},{},{},{}))[direction] or {}
    return {}


def door_style(room,direction):
    style=door_option(room,direction).get("style","Auto")
    if style!="Auto":
        return style
    spec=ROOM_SPECS[room]
    if spec and spec["wall"]=="Open air":
        return {"Street paving":"Cobblestones","Pier decking":"Deck boards"}.get(spec["floor"],"Open passage")
    return "Normal door"


def exit_span(room, direction):
    destination = ROOMS[room][1][direction]
    if destination < 0:
        return range(0)
    axis = 1 if direction<2 else 0
    size = dimensions(room)[axis]
    other_size = dimensions(destination)[axis]
    default = 7 if outdoors(room) or outdoors(destination) else 2
    requested = door_option(room,direction).get("width")
    opposite = door_option(destination,direction^1).get("width")
    width = min(size,other_size,requested or opposite or default,opposite or requested or default)
    start = (size-width)//2
    return range(start,start+width)


def boundary_tile(room,direction,lateral):
    width,height = dimensions(room)
    return ((width-1,lateral),(0,lateral),(lateral,height-1),(lateral,0))[direction]


def by_name(name):
    return next(i for i, row in enumerate(ROOMS) if row[0] == name)

CLUES = {
    1: ("Nora's statement", "Talk to Nora at the marked tile.", "statement"),
    3: ("Payoff ledger", "The ledger links the Post to Voss.", "ledger"),
    4: ("Cabinet contract", "Use the pistol to open Voss's cabinet.", "contract"),
    by_name("Grand Hotel"): ("Hotel register", "A guest register carries Voss's alias.", "register"),
    by_name("Customs desk"): ("Parcel ticket", "The parcel stub points to the docks.", "ticket"),
    by_name("Permit counter"): ("Customs stamp", "The stamp matches a forged permit.", "stamp"),
    by_name("Brass Anchor"): ("Brass key", "The brass key is tagged 'Locker 17'.", "key"),
    by_name("Locker 17"): ("Smuggling manifest", "The manifest ties Voss to the shipment.", "manifest"),
}
for bit, i in enumerate(CLUES):
    title, exits, _, props = ROOMS[i]
    ROOMS[i] = title, exits, 1 << bit, props

assert len(ROOMS) == 100, len(ROOMS)

# The built-in itinerary also serves as the editor's starting template.
BUILTIN_ROOMS = tuple((name, tuple(doors), clue) for name, doors, clue, _ in ROOMS)
BUILTIN_DISTRICTS = tuple(ROOM_DISTRICTS)
BUILTIN_VARIANTS = tuple(ROOM_VARIANTS)
BUILTIN_CLUES = dict(CLUES)
MAX_ROOMS = 128
PROTECTED = frozenset(range(6)) | BUILTIN_CLUES.keys()
ROOM_SPECS = [None] * len(ROOMS)
ROOM_SOURCE_NAMES = [row[0] for row in ROOMS]
EVIDENCE = []
EVIDENCE_BY_ROOM = {}
EVIDENCE_TILES = {}
MAX_COLLISION_SIZE = (GRID_STRIDE - 1) * 1.25 + 1


def collision_size(size):
    if (not isinstance(size, (list, tuple)) or len(size) != 2
            or any(type(value) not in (int, float) or not 0 < value <= MAX_COLLISION_SIZE for value in size)):
        raise ValueError(f"Width and depth must each be greater than 0 and at most {MAX_COLLISION_SIZE:g} floor units.")
    return tuple(size)


def apply_design(design):
    entries = design["rooms"]
    if design.get("version") != 1 or not 6 <= len(entries) <= MAX_ROOMS:
        raise ValueError(f"Use a version 1 design with 6 to {MAX_ROOMS} rooms.")
    ids = [row["id"] for row in entries]
    case=design.get("case")
    protected=frozenset((0,)) if case else PROTECTED
    if len(set(ids)) != len(ids) or not protected <= set(ids):
        raise ValueError("The design has duplicate IDs or is missing a story room.")
    locations=case["locations"] if case else LEGACY_LOCATIONS
    entries = sorted(entries, key=lambda row: ids.index(row["id"]) if row["id"] >= 6 else row["id"]-6)
    indices = {row["id"]: i for i,row in enumerate(entries)}
    names = [row["name"].strip() for row in entries]
    if any(not name or len(name) > 34 for name in names) or len(set(names)) != len(names):
        raise ValueError("Use unique room names between 1 and 34 characters.")
    for row in entries:
        size=row.get("size",[11,11] if row["id"]==0 else [9,9])
        if len(size)!=2 or any(n not in DIMENSIONS or type(n) is not int for n in size):
            raise ValueError(f"{row['name']}: set each grid axis to 5–{GRID_STRIDE} tiles.")
        ammo=row.get("ammo")
        if ammo is not None and (not isinstance(ammo,list) or len(ammo)!=2
                                or any(type(n) is not int or not 0<=n<limit for n,limit in zip(ammo,size))):
            raise ValueError(f"{row['name']}: place the ammo refill on the floor.")
        options=row.get("door_options", [{}]*4)
        if len(options)!=4 or any(not isinstance(option,dict)
                                 or option.get("style","Auto") not in DOOR_STYLES
                                 or option.get("stone_size","Medium") not in ("Small","Medium","Large")
                                 or ("width" in option and (type(option["width"]) is not int
                                                            or not 1<=option["width"]<=GRID_STRIDE))
                                 for option in options):
            raise ValueError(f"{row['name']}: invalid doorway style or width.")
        if row["district"] not in locations or len(row["doors"]) != 4:
            raise ValueError(f"Invalid district or door list for {row['name']}.")
        for direction, target in enumerate(row["doors"]):
            if target is None:
                continue
            if target == row["id"] or target not in indices or entries[indices[target]]["doors"][direction^1]!=row["id"]:
                raise ValueError(f"The doors at {row['name']} must connect at opposite sides.")
    clue_rows=design.get("clues")
    if case:
        validate_case(case,entries,clue_rows)
    art = design.get("art", {})
    collisions = art.get("collisions", {})
    if not isinstance(collisions, dict):
        raise ValueError("Object collision sizes must be stored by model name.")
    for name, size in collisions.items():
        try:
            collision_size(size)
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from error
    LOCATIONS.clear()
    LOCATIONS.update(locations)
    SCENES[:]=locations
    CASE.clear()
    if case:
        CASE.update(case)
    ART.clear()
    ART.update(art)
    ROOMS[:] = [
        (name,[indices[target] if target is not None else -1 for target in row["doors"]],
         BUILTIN_ROOMS[row["id"]][2] if 0<=row["id"]<len(BUILTIN_ROOMS) else 0,[])
        for name,row in zip(names,entries)
    ]
    ROOM_DISTRICTS[:] = [row["district"] for row in entries]
    ROOM_VARIANTS[:] = [row.get("variant",0) for row in entries]
    ROOM_SPECS[:] = entries
    ROOM_SOURCE_NAMES[:] = [
        BUILTIN_ROOMS[row.get("source",row["id"])][0] if 0<=row.get("source",row["id"])<len(BUILTIN_ROOMS) else row["name"]
        for row in entries
    ]
    clue_rows=design.get("clues")
    if clue_rows is None:
        clue_rows=defaults([dict(row,source=source) for row,source in zip(entries,ROOM_SOURCE_NAMES)])
    count=len(clue_rows) if CASE else 50
    if len(clue_rows)!=count or sorted(clue["id"] for clue in clue_rows)!=list(range(count)):
        raise ValueError("The clues need consecutive unique IDs starting at zero.")
    claimed=set()
    for clue in clue_rows:
        room=clue["room"]
        if room is not None and (room not in indices or room in claimed):
            raise ValueError(f"{clue['name']}: give each placed clue its own room.")
        if room is not None:
            claimed.add(room)
        if (not 1<=len(clue["name"].strip())<=40 or len(clue["note"])>42
                or clue["icon"] not in ICONS or clue["lock"] not in LOCKS
                or type(clue["required"]) is not bool):
            raise ValueError(f"{clue['name']}: invalid clue text, graphic or lock.")
        tile=clue["tile"]
        if tile is not None and (len(tile)!=2 or any(type(n) is not int or not 0<=n<GRID_STRIDE for n in tile)):
            raise ValueError(f"{clue['name']}: choose a valid clue tile.")
    EVIDENCE[:]=sorted(clue_rows,key=lambda clue:clue["id"])
    EVIDENCE_BY_ROOM.clear()
    EVIDENCE_BY_ROOM.update((indices[clue["room"]],clue) for clue in EVIDENCE if clue["room"] is not None)
    EVIDENCE_TILES.clear()
    CLUES.clear()
    CLUES.update((index,(clue["name"],"Inspect the clue.",clue["icon"]))
                 for index,clue in EVIDENCE_BY_ROOM.items())
    for index,clue in EVIDENCE_BY_ROOM.items():
        if clue["tile"] is not None:
            EVIDENCE_TILES[index]=tuple(clue["tile"])

def _load_project_design():
    import json
    import os
    from pathlib import Path

    if os.environ.get("LAPI_BUILTIN") == "1":
        return
    path = Path(os.environ.get("LAPI_DESIGN") or Path(__file__).with_name("falcon-design.json"))
    if path.exists():
        apply_design(json.loads(path.read_text(encoding="utf-8")))


_load_project_design()
