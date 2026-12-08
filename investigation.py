"""Validate and compile an authored investigation for the Next case engine."""
from collections import deque

from typography import bitmap_text

ACTIONS = ("inspect", "talk", "use")
CATEGORIES = ("Evidence","Witness claim","Contradiction","Timeline","Motive")
MAX_EVIDENCE = 72
MAX_DEDUCTIONS = 32
MAX_ROOM_ACTORS = 2


def validate_case(case, rooms, clues):
    chapters = case["chapters"]
    recipes = case["deductions"]
    room_ids = {room["id"] for room in rooms}
    people = case["people"]
    if not 1 <= len(chapters) <= 16 or not 1 <= len(recipes) <= MAX_DEDUCTIONS:
        raise ValueError("Use 1–16 chapters and 1–32 deductions.")
    if not 1 <= len(clues) <= MAX_EVIDENCE or len(case["endings"])!=5:
        raise ValueError("Use 1–72 clues and five endings.")
    if any(not 1 <= row.get("chapter",1) <= len(chapters) for row in (*rooms,*clues)):
        raise ValueError("Choose a chapter in the case for each room and clue.")
    if not {case["exchange_room"], case["baggage_room"],case["building_access"]["room"]} <= room_ids:
        raise ValueError("The exchange, baggage and reception access rooms must exist.")
    if not case["building_access"]["any"] or min(case["building_access"]["any"])<0 or max(case["building_access"]["any"])>=len(clues):
        raise ValueError("Reception must accept at least one valid evidence ID.")
    if len(case["locations"])>31 or any(room["district"] not in case["locations"] for room in rooms):
        raise ValueError("Assign each room to one of up to 31 districts.")
    hooks=case["interactions"]
    if any(not 0<=hooks[key]<len(clues) for key in ("show_target","show_evidence","parcel_clue","baggage_clue")):
        raise ValueError("Interaction rules must reference existing clues.")
    if not 0<=hooks["final_deduction"]<len(recipes):
        raise ValueError("The accusation must reference an existing deduction.")
    seen = set()
    for row in recipes:
        selected = frozenset(row["clues"])
        if (len(selected)!=len(row["clues"]) or not 2<=len(selected)<=8
                or not selected <= set(range(len(clues))) or selected in seen
                or not 1<=row["chapter"]<=len(chapters)):
            raise ValueError(f"Invalid or duplicate recipe for {row['name']}.")
        seen.add(selected)
    for room in rooms:
        actors=room.get("actors",[])
        if len(actors)>MAX_ROOM_ACTORS or any(
            a["person"] not in people or not 1<=a["chapter"]<=a["until"]<=len(chapters)
            for a in actors):
            raise ValueError(f"{room['name']}: assign up to two cast members with valid schedules.")
        width,depth=room.get("size",(11,11) if room["id"]==0 else (9,9))
        for actor in actors:
            tile=actor.get("tile")
            if (tile is not None and (not isinstance(tile,list) or len(tile)!=2
                    or any(type(n) is not int or not 0<=n<limit for n,limit in zip(tile,(width,depth))))):
                raise ValueError(f"{room['name']}: place characters inside the floor.")
    for clue in clues:
        if clue.get("action","inspect") not in ACTIONS or clue.get("category","Evidence") not in CATEGORIES:
            raise ValueError(f"{clue['name']}: choose a supported interaction and notebook category.")
    events=case.get("events",[])
    if len(events)>16 or any(row["room"] not in room_ids or not 1<=row["chapter"]<=len(chapters)
                             or len(row["line"])>41 for row in events):
        raise ValueError("Use up to 16 scheduled room events with 41-character lines.")
    for number,row in enumerate(chapters,1):
        if any(i not in range(len(clues)) or clues[i]["chapter"]>number for i in row["requires"]):
            raise ValueError(f"{row['name']}: a required clue is invalid or activated later.")
        if not any(recipe["chapter"]==number for recipe in recipes):
            raise ValueError(f"{row['name']}: add at least one deduction.")
    for recipe in recipes:
        if any(clues[i]["chapter"]>recipe["chapter"] for i in recipe["clues"]):
            raise ValueError(f"{recipe['name']}: a clue activates after this deduction.")
    fire=case.get("fire")
    if fire and (fire["room"] not in room_ids or not 1<=fire["from"]<fire["until"]<=len(chapters)+1):
        raise ValueError("The closed fire area needs a valid room and chapter range.")
    by_id={room["id"]:room for room in rooms}
    for phase in range(1,len(chapters)+1):
        blocked=(fire["room"] if fire and fire["from"]<=phase<fire["until"] else None)
        pending=deque([0])
        seen_rooms={0}
        while pending:
            for destination in by_id[pending.popleft()]["doors"]:
                if (destination is not None and destination!=blocked and destination not in seen_rooms
                        and by_id[destination].get("chapter",1)<=phase):
                    seen_rooms.add(destination)
                    pending.append(destination)
        relevant={i for recipe in recipes if recipe["chapter"]==phase for i in recipe["clues"]}
        relevant.update(chapters[phase-1]["requires"])
        for i in relevant:
            if clues[i]["room"] not in seen_rooms:
                raise ValueError(f"Chapter {phase}: {clues[i]['name']} cannot be reached in time.")


def write_case(out, case, rooms, clues):
    indexes={r["id"]:i for i,r in enumerate(rooms)}
    def array(name, values):
        out.write(f"{name}: db "+",".join(map(str,values))+"\n")
    array("chapter_days",(chapter.get("day",1) for chapter in case["chapters"]))
    array("music_rooms",(int(r.get("music",False)) for r in rooms))
    for name,value in case["interactions"].items():
        out.write(f"{name.upper()} EQU {value}\n")
    array("chapter_rooms",(r.get("chapter",1) for r in rooms))
    array("chapter_clues",(r["chapter"] for r in clues))
    array("clue_actions",(ACTIONS.index(r.get("action","inspect")) for r in clues))
    array("chapter_extras",(*[v for chapter in case["chapters"]
                              for v in (*chapter["requires"],255)],255))
    for name,key in (("EXCHANGE_ROOM","exchange_room"),("BAGGAGE_ROOM","baggage_room")):
        out.write(f"{name} EQU {indexes[case[key]]}\n")
    out.write(f"RECEPTION_ROOM EQU {indexes[case['building_access']['room']]}\n")
    array("reception_evidence",(*case["building_access"]["any"],255))
    fire=case.get("fire",{})
    out.write(f"FIRE_ROOM EQU {indexes.get(fire.get('room'),255)}\n")
    out.write(f"FIRE_BEGIN EQU {fire.get('from',0)}\nFIRE_END EQU {fire.get('until',0)}\n")
    array("case_events",(*[value for event in case.get("events",[])
                            for value in (indexes[event["room"]],event["chapter"])],255))
    out.write("deduction_table:\n")
    usage=[0]*len(clues)
    for i,recipe in enumerate(case["deductions"]):
        members=recipe["clues"]
        for clue in members:
            usage[clue] |= 1<<i
        values=(recipe["chapter"],len(members)|(0 if recipe.get("required",True) else 128),
                *members,*([255]*(8-len(members))))
        out.write("    db "+",".join(map(str,values))+"\n")
    out.write("clue_deduction_masks:\n")
    for mask in usage:
        out.write("    db "+",".join(map(str,mask.to_bytes(4,"little")))+"\n")
