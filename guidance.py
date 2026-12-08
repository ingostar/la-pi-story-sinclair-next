"""Compile case routing and readable Spectrum Next text glyphs."""
from collections import deque

from PIL import Image, ImageDraw

from rooms import CASE, EVIDENCE, ROOM_SPECS, ROOMS
from typography import bitmap_text, font

NOTICES = (
    "Pistol picked up.",
    "Locked. Get the pistol from the office.",
    "Locked. I need the brass key.",
    "Finish the case before leaving.",
    "I've already filed that clue.",
    "No lead here.",
    "Back at the office. Your clues are safe.",
    "Clue filed.",
    "This lead is for a later chapter.",
    "Show the clerk the receipt or label.",
    "Check the notebook for your next lead.",
    "The falcon is now out of baggage claim.",
    "Find the baggage receipt and retrieve it.",
    "Case saved.",
    "Could not save the case.",
    "Effie: compare the evidence in your file.",
    "Show Thursby's description first.",
    "Fire damage. Take the deck route.",
)

DEDUCTION_STEPS = {
    "Meeting location": "Bush & Stockton: inspect the passage.",
    "Brass Anchor located": "Go to the Brass Anchor piano lounge.",
    "Archer knew the killer": "Take the lead to the Brass Anchor.",
    "Coronet connection": "Go to Coronet reception and talk.",
    "Leblanc alias": "Check the lounge and use Thursby evidence.",
    "Thursby at the Anchor": "Use E at the marked lounge witness.",
    "Sister story fabricated": "Search Brigid's Coronet apartment.",
    "Overseas connection": "Trace the black bird; go to Belvedere.",
    "The valuable black bird": "Question Cairo at the Belvedere.",
    "C.G. is Casper Gutman": "Look for Gutman at the Alexandria.",
    "Gutman suite located": "Go to Gutman's suite at the Alexandria.",
    "Historical value": "Check the port and shipping records.",
    "Shipping lead": "Go to the waterfront administration.",
    "Brigid arranged the meeting": "Read the port schedule at Alexandria.",
    "La Paloma carries the bird": "Check the waterfront and board La Paloma.",
    "Jacobi removed the package": "Follow the parcel to the railway station.",
    "Cargo link confirmed": "Use E at railway baggage claim.",
    "Wilmer linked to both deaths": "Recheck Archer's evidence separately.",
    "Archer murder is separate": "Take the parcel to Spade's living room.",
    "Counterfeit confirmed": "Review Archer's evidence before deciding.",
    "Archer accusation proved": "Use E in Spade's living room to decide.",
}


def route_table():
    indexes = {room["id"]: i for i, room in enumerate(ROOM_SPECS)}
    goals = (0, *(indexes.get(clue["room"]) for clue in EVIDENCE), indexes[CASE["exchange_room"]] if CASE else 5)
    rows = [[] for _ in ROOMS]
    for goal in goals:
        distance = {} if goal is None else {goal: 0}
        queue = deque(distance)
        while queue:
            current = queue.popleft()
            for neighbor in ROOMS[current][1]:
                if neighbor >= 0 and neighbor not in distance:
                    distance[neighbor] = distance[current] + 1
                    queue.append(neighbor)
        for r, (_, exits, _, _) in enumerate(ROOMS):
            d = distance.get(r, 63)
            direction = next((i for i, n in enumerate(exits) if distance.get(n, 255) < d), 0)
            rows[r].append(4*min(d, 62)+direction if r in distance else 255)
    return rows


GLYPHS = {
    "A": "0e11111f111111", "B": "1e11111e11111e", "C": "0f10101010100f",
    "D": "1e11111111111e", "E": "1f10101e10101f", "F": "1f10101e101010",
    "G": "0f10101711110f", "H": "1111111f111111", "I": "0e04040404040e",
    "J": "0702020202120c", "K": "11121418141211", "L": "1010101010101f",
    "M": "111b1515111111", "N": "11191915131311", "O": "0e11111111110e",
    "P": "1e11111e101010", "Q": "0e11111115120d", "R": "1e11111e141211",
    "S": "0e11100e01110e", "T": "1f040404040404", "U": "1111111111110e",
    "V": "11111111110a04", "W": "11111115151b11", "X": "11110a040a1111",
    "Y": "11110a04040404", "Z": "1f01020408101f",
    "0": "0e11131519110e", "1": "040c040404040e", "2": "0e11010204081f",
    "3": "1e01010601111e", "4": "02060a121f0202", "5": "1f10101e01011e",
    "6": "0608101e11110e", "7": "1f010204080808", "8": "0e11110e11110e",
    "9": "0e11110f01020c",
}


def glyph_atlas():
    from pixel_assets import artwork
    atlas=Image.new("RGBA",(112,60))
    for i in range(95):
        char=chr(i+32)
        if char.upper() in GLYPHS:
            mask=Image.new("L",(7,10))
            pattern=bytes.fromhex(GLYPHS[char.upper()])
            for y,row in enumerate(pattern,1):
                for x in range(5):
                    if row&(16>>x):
                        mask.putpixel((x+1,y),255)
        else:
            supersampled=Image.new("L",(21,30))
            ImageDraw.Draw(supersampled).text((1,23),char,fill=255,font=font(28,"Mono-Bold"),anchor="ls")
            mask=supersampled.resize((7,10),Image.Resampling.BOX).point(lambda a:255 if a>=93 else 0)
        tile=Image.new("RGBA",(7,10),"white")
        tile.putalpha(mask)
        atlas.paste(tile,(i%16*7,i//16*10))
    return artwork("font/menu",atlas)


def write_guidance(build):
    glyphs=bytearray()
    alpha=glyph_atlas().getchannel("A")
    for i in range(95):
        left,top=i%16*7,i//16*10
        for x in range(7):
            for first,last in ((0,8),(8,10)):
                glyphs.append(sum(int(alpha.getpixel((left+x,top+y))>=112)<<(7+first-y)
                                  for y in range(first,last)))
    (build / "hud_glyphs.bin").write_bytes(glyphs)
    names = tuple(bitmap_text(clue["name"],23) for clue in EVIDENCE)
    with (build / "guidance.inc").open("w") as out:
        events=tuple(bitmap_text(e["line"],41) for e in CASE.get("events",[]))
        blocks=[
            ("goal_names", ("Get the pistol", *names, "Return to the street")),
            ("goal_local", ("Act at the side table", *(f"Act: {name[:21]}" for name in names), "Act at the street marker")),
            ("notices", (*NOTICES, *events, *("",)*(16-len(events)),
                         "Pistol empty. Find an ammo box.", "Refilled: six rounds.",
                         "The pistol is already full.",
                         "No compatible save could be loaded.",
                         "Save denied. Check write access.")),
            ("lead_directions", ("SE ", "NW ", "SW ", "NE ")),
        ]
        if CASE:
            blocks.extend((
                ("chapter_hints",tuple(bitmap_text(c["hint"],40) for c in CASE["chapters"])),
                ("deduction_names",tuple(bitmap_text("Matched: "+c["name"],40) for c in CASE["deductions"])),
                ("deduction_steps",tuple(bitmap_text(c.get("next",DEDUCTION_STEPS.get(
                    c["name"],CASE["chapters"][min(c["chapter"],len(CASE["chapters"])-1)]["hint"])),40)
                    for c in CASE["deductions"])),
            ))
        for label,strings in blocks:
            out.write(f"{label}:\n")
            for index in range(len(strings)):
                out.write(f"    dw {label}_{index}\n")
            for index, value in enumerate(strings):
                data = ",".join(map(str,value.encode("ascii")+b"\0"))
                out.write(f"{label}_{index}: db {data}\n")
        out.write('hud_glyphs: INCBIN "build/hud_glyphs.bin"\n')
