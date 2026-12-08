"""Original isometric rooms assembled from four-way furniture models."""
from typography import font as game_font
from dataclasses import dataclass
from functools import lru_cache
from math import cos, sin, tau
from random import Random

from PIL import Image, ImageDraw

from office import (
    BOOKCASE, CABINET, DESKTOP, RECORDS_TABLE, SOFA_ARMS, SOFA_BASE, SWITCHBOARD,
    Furniture, FurniturePose, STEP_DIRECTIONS, _filing_cabinet, _sofa,
    _bookcase, _desk, _records_table, _switchboard, _doorway, _draw_doorways, _draw_furniture, _line3,
    TEXTURE_END, _poly, _tile_floor, _walls, floor_bounds, point, room_barriers,
)
from rooms import CASE, CLUES, ROOMS, ROOM_DISTRICTS, ROOM_VARIANTS, SCENES, EVIDENCE_TILES, boundary_tile, dimensions, exit_span, story_tile
from sets import KINDS, SECONDARY, SPECIFIC
from wide import WIDTH, HEIGHT, FLOOR_HEIGHT


LANDMARKS = {
    "Brass Anchor": ("bar", "bottles", "sofa", "table"),
    "Brass Lantern": ("bar", "bottles", "stool", "radio"),
    "Blue Note piano club": ("piano", "stage", "table", "lamp"),
    "The Lounge": ("sofa", "cards", "bar", "lamp"),
    "Docks": ("crate", "rope", "barrel", "lamp"),
    "Factory": ("machine", "machine", "pipe", "crate"),
    "Cemetery": ("grave", "grave", "tree", "bench"),
    "Mansion": ("stair", "sofa", "painting", "table"),
    "Theatre": ("stage", "pew", "pew", "ticket"),
    "Alleys": ("brick", "bin", "lamp", "crate"),
    "Apartment": ("sofa", "radio", "table", "lamp"),
    "Police station": ("counter", "files", "bench", "lamp"),
    "City hall": ("lectern", "counter", "files", "bench"),
    "Riverside park": ("fountain", "bench", "tree", "flowers"),
    "Grand Hotel": ("counter", "sofa", "luggage", "lamp"),
    "Bank": ("counter", "safe", "desk", "files"),
    "Courthouse": ("lectern", "pew", "bars", "desk"),
    "Warehouse district": ("crate", "rack", "crate", "barrel"),
    "St. Mary's Hospital": ("counter", "screen", "bed", "cabinet"),
    "Riverton Post": ("press", "desk", "papers", "files"),
    "Chinatown": ("awning", "lantern", "crate", "bench"),
}
MUSIC_ROOMS = {
    "Brass Anchor", "Brass Lantern", "Blue Note piano club", "The Lounge",
    "Public bar", "Red salon", "Card room", "Bandstand",
}
ROOM_EXTRAS = {
    "Docks": ("bollard","cargo_net"),
    "Pier lookout": ("bollard","rope"),
    "Ferry ramp": ("bollard","lamp"),
    "Net loft": ("cargo_net","barrel"),
    "Night market": ("produce","produce"),
    "Herbalist shop": ("produce","cabinet"),
    "Lantern kitchen": ("icebox","prep"),
    "Landlady kitchen": ("icebox","prep"),
    "Receiving ward": ("trolley","screen"),
    "Night pharmacy": ("trolley","bottles"),
    "Print floor": ("ink_table","papers"),
    "Riverton Post": ("ink_table","radio"),
    "Photo lab": ("darkroom","cabinet"),
    "Boiler room": ("meter","valve"),
    "Machine floor": ("meter","toolbench"),
    "Holding cells": ("stool","bin"),
    "Teller gallery": ("paytray","cabinet"),
    "Permit counter": ("paytray","papers"),
    "Bell desk": ("luggage","bell"),
    "Projection booth": ("reels","stool"),
    "Picture gallery": ("painting","painting"),
    "Cemetery": ("flowers","grave"),
    "Locker 17": ("cargo_net","lamp"),
}
KIND_EXTRAS = {
    "stairs": ("banister","lamp"), "stock": ("cargo_net","crate"),
    "press": ("ink_table","papers"), "dock": ("bollard","rope"),
    "garden": ("flowers","bench"), "grave": ("flowers","lamp"),
    "machine": ("toolbench","meter"), "boiler": ("meter","valve"),
    "kitchen": ("icebox","prep"), "photo": ("darkroom","reels"),
    "ward": ("trolley","screen"), "dressing": ("screen","luggage"),
    "vault": ("chest","cabinet"), "meeting": ("papers","chair"),
    "home": ("radio","luggage"), "jail": ("bin","stool"),
    "alley": ("bin","crate"),
}

OVERRIDES = {
    "Press archive": ("papers", "files", "rack", "desk"),
    "Voss's strongroom": ("safe", "chest", "files", "lamp"),
    "Customs desk": ("desk", "crate", "files", "rope"),
    "Locker 17": ("locker", "locker", "crate", "bench"),
    "Night market": ("awning", "counter", "lantern", "crate"),
    "Herbalist shop": ("counter", "bottles", "rack", "lantern"),
    "Holding cells": ("bars", "bed", "bench", "bars"),
}
OPEN_AIR = {
    "street", "dock", "grave", "garden", "fountain", "alley",
}
OPEN_ROOMS = {"Night market", "Iron gates", "Chapel walk", "Crate yard", "Fire escape"}

OAK = ("#997049", "#53392e", "#71513b")
STEEL = ("#7a8791", "#43505d", "#59636a")
BRASS = ("#ccaa66", "#70533d", "#9a733f")
CLOTH = ("#c9b9a0", "#766978", "#9a8d91")
STONE = ("#96958b", "#4e5860", "#6b7175")
LEATHER = ("#96505a", "#462e3c", "#693643")
GREEN = ("#68804d", "#314d44", "#486342")
BLACK = ("#5a5b65", "#282934", "#3b3b45")
WALLS = ("#303e43", "#483e49", "#3b4950", "#4f453d", "#3e4740", "#4a3944")

# Every model uses the same coordinates for paint, depth, and its floor outline.
@dataclass(frozen=True)
class Fixture:
    width: float
    length: float
    parts: tuple
    front: tuple = ()

    @property
    def bounds(self):
        return (0, 0, self.width, self.length)

    def draw(self, draw, depth, pose):
        for rect, low, high, colours in self.parts:
            pose.box(draw,depth,rect,low,high,*colours)
        if pose.front_visible:
            front_y = self.length+.006
            for x0,x1,z0,z1,colour in self.front:
                pose.polygon(draw,((x0,front_y,z0),(x1,front_y,z0),
                                   (x1,front_y,z1),(x0,front_y,z1)),colour)


def cabinet(w, d, h, colours, panels=1, hardware="handle"):
    fronts = []
    for index in range(panels):
        z0,z1 = index*h/panels+2,(index+1)*h/panels-2
        fronts.append((.08,w-.08,z0,z1,colours[2]))
        if hardware == "dial":
            fronts.append((w*.38,w*.64,z0+5,z1-5,"#a99874"))
            fronts.append((w*.44,w*.58,(z0+z1)/2-2,(z0+z1)/2+2,"#3a3235"))
        else:
            fronts.append((w*.38,w*.62,(z0+z1)/2,(z0+z1)/2+2,"#c9a76a"))
    return Fixture(w,d,(((0,0,w,d),0,h,colours),),tuple(fronts))


def platform(w,d,h,colours=OAK):
    return Fixture(w,d,(((0,0,w,d),0,h,colours),))


def table(w,d,h=17,colours=OAK,top_items=()):
    legs = tuple(((x,y,x+.22,y+.22),0,h-2,colours)
                 for x,y in ((.07,.07),(w-.29,.07),(.07,d-.29),(w-.29,d-.29)))
    return Fixture(w,d,(*legs,((0,0,w,d),h-2,h,colours),*top_items))


def bookshelf(w=2.65,d=.9,h=39,colours=OAK,style="bottles"):
    parts = [((0,0,w,d),0,h,colours)]
    fronts = []
    for z in (7,17,27):
        fronts.append((.08,w-.08,z,z+2,"#b08a5e"))
        for index in range(6):
            x = .17+index*(w-.34)/6
            shade = ("#8c6558","#9a8d67","#6c8786","#a67264","#62758b","#708157")[index]
            item_width = .18 if style=="bottles" else .29
            fronts.append((x,x+item_width,z+2,z+5+index%3,shade))
    return Fixture(w,d,tuple(parts),tuple(fronts))


def stairs():
    return Fixture(2.65,2.1,tuple(
        ((0,step*.26,2.65,(step+1)*.26),0,31-step*4,OAK)
        for step in range(8)
    ))


class Bed(Fixture):
    def draw(self, draw, depth, pose):
        def headboard():
            pose.box(draw,depth,(0,0,self.width,.15),0,24,*OAK)

        if pose.front_visible:
            headboard()
        super().draw(draw,depth,pose)
        if not pose.front_visible:
            headboard()


def bed(colours=CLOTH):
    return Bed(1.48,2.65,(
        ((0,0,1.48,2.65),0,7,OAK),
        ((.06,.07,1.42,2.58),7,12,colours),
        ((.08,.74,1.4,2.51),12,14,STEEL),
        ((.27,.16,1.18,.66),12,15,("#ebe0c4","#9b8e88","#bdb3a2")),
    ))


def canopy():
    return Fixture(2.9,1.9,(
        ((.1,.05,.23,.18),0,32,OAK),((2.67,.05,2.8,.18),0,32,OAK),
        ((.1,1.68,.23,1.81),0,30,OAK),((2.67,1.68,2.8,1.81),0,30,OAK),
        *tuple(((n*.48,0,(n+1)*.48,1.9),30,33,LEATHER if n%2 else CLOTH)
               for n in range(6)),
    ))


def partition(w=2.5):
    return Fixture(w,.46,(
        *tuple(((i*.4,0,i*.4+.11,.34),0,38,STEEL) for i in range(round(w/.4))),
        ((0,0,w,.36),5,7,STEEL),((0,0,w,.36),33,35,STEEL),
    ))


@dataclass(frozen=True)
class Cylinder:
    width: float
    length: float
    height: int
    colours: tuple
    rings: tuple = ()

    @property
    def bounds(self):
        return (0,0,self.width,self.length)

    def draw(self, draw, depth, pose):
        rim = [(self.width/2*(1+cos(tau*n/24)),
                self.length/2*(1+sin(tau*n/24))) for n in range(24)]
        faces = sorted(zip(rim,rim[1:]+rim[:1]),
                       key=lambda edge: sum(point(*pose.transform(*p))[1] for p in edge))
        top,side,front = self.colours
        for face_index,(a,b) in enumerate(faces):
            colour = (side,front,top,front)[face_index//6]
            pose.polygon(draw,((*a,0),(*b,0),(*b,self.height),(*a,self.height)),colour,None)
            for z in self.rings:
                pose.polygon(draw,((*a,z),(*b,z),(*b,z+2),(*a,z+2)),"#454450",None)
        pose.polygon(draw,[(*p,self.height) for p in rim],top)


@dataclass(frozen=True)
class Tree:
    width: float = 1.8
    length: float = 1.7

    @property
    def bounds(self):
        return (0,0,self.width,self.length)

    def draw(self, draw, depth, pose):
        pose.box(draw,depth,(.69,.63,1.08,1.09),0,32,*OAK)
        clusters = ((.60,.57,35,7), (1.15,.52,37,7), (.74,1.16,40,8),
                    (.91,.72,47,7), (1.22,1.16,44,7), (.51,1.19,45,6))
        for x,y,z,r in sorted(clusters,key=lambda item: point(*pose.transform(*item[:2]))[1]):
            sx,sy = point(*pose.transform(x,y,z))
            draw.ellipse((sx-r,sy-r,sx+r,sy+r),fill="#4a6548",outline="#303f3c")
            draw.arc((sx-r+2,sy-r+1,sx+r-2,sy+r-3),178,288,fill="#819163")


def flowers():
    return Fixture(1.25,1,(
        ((.08,.10,1.18,.93),0,5,OAK),
        ((.12,.12,1.13,.86),5,8,GREEN),
        ((.18,.23,.39,.47),8,11,LEATHER),
        ((.67,.42,.98,.66),8,11,BRASS),
        ((.87,.28,1.06,.47),8,11,CLOTH),
    ))


def lamp(colours=BRASS,h=37):
    return Fixture(.72,.7,(
        ((0,0,.72,.7),0,3,BRASS),
        ((.26,.25,.45,.44),3,h,BRASS),
        ((.02,.02,.7,.68),h-5,h+1,colours),
        ((.12,.12,.58,.56),h+1,h+4,colours),
    ))


def console(shape):
    if shape == "piano":
        return Fixture(2.75,1.48,(
            ((0,.05,2.75,1.08),0,35,BLACK),
            ((0,1.07,2.75,1.48),15,20,BLACK),
            *tuple(((.13+i*.18,1.12,.24+i*.18,1.42),20,21,CLOTH) for i in range(14)),
            ((.19,1.19,.37,1.38),0,16,BLACK),
            ((2.36,1.19,2.54,1.38),0,16,BLACK),
        ))
    if shape == "press":
        return Fixture(2.5,1.7,(
            ((0,0,2.5,1.7),0,11,STEEL),
            ((.1,0,.45,1.7),11,35,STEEL),((2.05,0,2.4,1.7),11,35,STEEL),
            ((.12,.17,2.35,.54),27,36,BLACK),
            ((.47,.68,2.03,1.52),11,13,CLOTH),
            ((.50,.75,1.95,1.30),13,15,OAK),
        ))
    if shape == "range":
        rings = tuple(((x,y,x+.46,y+.32),19,21,BLACK)
                      for x in (.24,1.25) for y in (.22,.8))
        return Fixture(2.0,1.35,(((0,0,2,1.35),0,19,STEEL),*rings),
                       ((.34,1.66,4,13,"#34323b"),(.68,1.32,13,15,"#c2a17c")))
    if shape == "sink":
        return Fixture(1.85,1.25,(
            ((0,0,1.85,1.25),0,17,STEEL),
            ((.14,.12,1.71,1.11),17,18,BLACK),
            ((.85,.17,1.02,.34),18,25,BRASS),
            ((.85,.26,1.02,.58),24,25,BRASS),
        ))
    return Fixture(2,1.5,(
        ((0,0,2,1.5),0,12,STEEL),
        ((.25,.14,1.71,1.24),12,27,BLACK),
        ((.57,.13,1.38,1.27),27,33,STEEL),
        ((.82,.2,1.14,.45),33,38,BRASS),
    ),((.43,1.5,4,9,"#ad946c"),))


def grand_piano(draw, depth, pose):
    outline = ((0,0),(1.65,0),(2.65,.38),(3,.86),(2.80,1.43),
               (2.24,1.72),(0,1.72))
    for x,y in ((.18,.21),(.19,1.48),(2.49,.89)):
        pose.box(draw,depth,(x,y,x+.15,y+.15),0,14,*BLACK)
    for a,b in zip(outline,(*outline[1:],outline[0])):
        pose.polygon(draw,((*a,13),(*b,13),(*b,22),(*a,22)),"#35323e")
    pose.polygon(draw,[(*xy,22) for xy in outline],"#5e5360","#2b2530")
    pose.polygon(draw,((0,.15,22),(.40,.15,22),(.40,1.57,22),(0,1.57,22)),
                 "#c2b3a0","#302a34")
    for i in range(12):
        y = .22+i*.113
        pose.line(draw,((.03,y,23),(.39,y,23)),"#332c36")
    pose.line(draw,((.57,.3,23),(2.21,.32,23),(2.63,.53,23)),"#886b58")
    pose.box(draw,depth,(.56,.51,.65,1.24),22,28,*BLACK)
    pose.polygon(draw,((.56,.58,25),(.56,1.16,25),(.56,1.11,28),(.56,.61,28)),
                 "#d7c7a1")


def equipment():
    return {
        "bollard": Cylinder(.8,.8,18,STEEL,(6,)),
        "cargo_net": Fixture(1.62,1.48,(
            ((0,0,1.62,1.48),0,10,OAK),
            *tuple(((x,.05,x+.06,1.43),10,11,BRASS) for x in (.17,.48,.8,1.1,1.43)),
            *tuple(((.01,y,1.61,y+.06),11,12,BRASS) for y in (.21,.58,.94,1.23)),
        )),
        "produce": table(1.95,1.1,15,top_items=(
            ((.1,.13,.68,.83),15,19,GREEN),((.72,.06,1.26,.91),15,20,BRASS),
            ((1.32,.18,1.81,.92),15,19,LEATHER),
        )),
        "icebox": cabinet(1.44,1.19,30,CLOTH,2),
        "prep": table(1.89,1.18,17,top_items=(((.21,.21,.74,.77),17,20,OAK),)),
        "trolley": table(1.43,1.18,17,STEEL,(((.14,.2,.86,.87),17,21,CLOTH),)),
        "ink_table": table(1.76,1.03,17,top_items=(((.19,.18,.44,.43),17,23,BLACK),
                                                       ((.65,.27,1.42,.79),17,18,CLOTH))),
        "darkroom": table(1.68,1.04,17,STEEL,(((.14,.13,1.48,.91),17,20,BLACK),)),
        "meter": cabinet(.96,.64,30,STEEL,1,"dial"),
        "valve": Cylinder(.64,.64,24,STEEL,(7,19)),
        "toolbench": table(1.95,1.07,18,STEEL,(((.30,.21,.91,.65),18,22,BLACK),)),
        "paytray": table(1.4,.97,18,OAK,(((.19,.12,1.20,.79),18,20,BRASS),)),
    }


MODELS = {
    **equipment(),
    **{k: cabinet(*spec) for k,spec in {
        "wardrobe": (1.9,1.04,46,OAK), "mirror": (1.7,.48,44,STEEL,1,"dial"),
        "safe": (1.96,1.53,39,STEEL,1,"dial"), "chest": (1.7,1.05,14,OAK),
        "locker": (1.48,.95,44,STEEL,2), "lift": (2.28,1.03,48,STEEL,1),
        "crate": (1.65,1.42,16,OAK,2), "luggage": (1.45,.96,13,LEATHER),
        "bin": (1.1,.97,17,STEEL), "lectern": (1.2,.92,29,OAK),
        "painting": (1.92,.45,39,OAK,1,"dial"), "projector": (1.46,1.1,22,BLACK,1,"dial"),
        "camera": (1.1,.85,29,BLACK,1,"dial"), "radio": (1.38,.85,17,OAK,1,"dial"),
        "screen": (2.18,.56,38,CLOTH,2), "brick": (2.54,.62,27,STONE,4),
        "ticket": (1.55,1.13,34,OAK), "bar": (3.12,1.20,23,OAK,2),
        "counter": (2.9,1.25,21,OAK,2),
    }.items()},
    "bed": bed(), "bench": table(2.33,.8,12), "pew": table(2.6,.92,15),
    "table": table(2,1.65), "chair": table(.83,.89,10), "stool": table(.73,.73,12),
    "desk": table(2.55,1.45,18,top_items=(((.28,.18,1,.54),18,21,CLOTH),)),
    "cards": table(2.15,1.72,17,GREEN,(((.67,.52,1.18,.8),17,19,CLOTH),)),
    "papers": table(2.32,1.2,18,top_items=(((.2,.25,.9,.9),18,24,CLOTH),((1.17,.42,1.89,.92),18,22,OAK))),
    "rack": bookshelf(w=2.35), "bottles": bookshelf(), "reels": bookshelf(w=1.73,h=31),
    "stair": stairs(), "banister": partition(1.85), "bars": partition(),
    "stage": platform(3.35,2.1,10,LEATHER), "ramp": platform(2.6,1.55,7),
    "barrel": Cylinder(1.22,1.18,22,OAK,(4,15)),
    "boiler": Cylinder(2.25,1.58,38,STEEL,(8,29)),
    "rope": Cylinder(1.13,1.03,6,BRASS,(2,)), "pipe": partition(1.5),
    "lamp": lamp(), "lantern": lamp(LEATHER,33), "bell": lamp(BRASS,7),
    "tree": Tree(), "flowers": flowers(),
    "fountain": Fixture(2.55,2.55,(((0,0,2.55,2.55),0,7,STONE),((.21,.21,2.34,2.34),7,8,STEEL),((.95,.95,1.63,1.63),8,23,STONE),((.7,.7,1.88,1.88),23,26,STEEL))),
    "grave": Fixture(1.52,2.20,(((0,0,1.52,2.2),0,4,STONE),((.31,.09,1.21,.42),4,21,STONE))),
    "awning": canopy(),
    "gazebo": Fixture(2.9,1.9,(
        ((0,0,2.9,1.9),0,5,STONE),
        *tuple(((x,y,x+.16,y+.16),5,34,OAK)
               for x in (.09,2.65) for y in (.08,1.64)),
        ((0,0,2.9,1.9),34,39,GREEN),
        ((.21,.19,2.69,1.72),39,44,GREEN),
    )),
    **{k: console(k) for k in ("piano","press","machine","range","sink")},
}
class HouseFacade(Fixture):
    def draw(self,draw,depth,pose):
        super().draw(draw,depth,pose)
        width=self.width
        side=self.length+.006 if pose.front_visible else -.006
        shades=("#d8c397","#65536b","#a58665")
        for z in (8,16,24,32,40,48,56):
            pose.line(draw,((.04,side,z),(width-.04,side,z)),"#875d53")
            for x in range(1,5):
                offset=x*.81+(.27 if z%16 else 0)
                pose.line(draw,((offset,side,z-8),(offset,side,z)),"#875d53")
        def plaster(x0,x1,z0,z1,colour):
            pose.polygon(draw,((x0,side,z0),(x1,side,z0),(x1,side,z1),(x0,side,z1)),colour)
        plaster(.47,1.47,0,36,shades[0])
        plaster(.59,1.35,0,32,"#473e51")
        plaster(2.28,3.73,27,53,shades[0])
        plaster(2.46,3.55,30,50,"#466879")
        pose.line(draw,((3,side,30),(3,side,50)),shades[0],2)
        pose.line(draw,((2.46,side,40),(3.55,side,40)),shades[0],2)
        pose.box(draw,depth,(-.12,-.1,width+.12,self.length+.13),61,66,*shades)


MODELS["House exterior wall"] = HouseFacade(4.25,.33,
    (((0,0,4.25,.33),0,62,("#bf8a6c","#72645f","#ad745e")),))
MODELS.update({
    "rotary telephone": Cylinder(.86,.72,8,BLACK,(2,5)),
    "telephone booth": cabinet(1.38,1.23,46,STEEL,2,"dial"),
    "streetcar stop": partition(2.1),
    "newspaper kiosk": canopy(),
    "tailor coat stand": lamp(OAK,38),
    "telegraph key desk": table(1.8,1.1,17,top_items=(((.34,.34,.83,.64),17,20,BRASS),)),
    "baggage cage": partition(2.2),
    "ship hatch": platform(1.7,1.4,5,STEEL),
    "ship helm": Cylinder(1.02,1.02,24,OAK,(7,18)),
    "morgue examination table": table(2.18,1.13,20,STEEL),
    "falcon display": table(1.4,1.05,16,top_items=(((.48,.34,.91,.70),16,25,BLACK),)),
    "hotel reception bell": lamp(BRASS,8),
    "smouldering cargo crate": cabinet(1.55,1.33,15,BLACK,2),
})
SHARED = {
    "office desk": (_desk,(DESKTOP,)),
    "bookcase": (_bookcase,(BOOKCASE,)),
    "sorting table": (_records_table,(RECORDS_TABLE,)),
    "grand piano": (grand_piano,((0,0,3,1.72),)),
    "files": (_filing_cabinet,(CABINET,)),
    "cabinet": (_filing_cabinet,(CABINET,)),
    "sofa": (_sofa,(SOFA_BASE,*SOFA_ARMS)),
    "switchboard": (_switchboard,(SWITCHBOARD,)),
}


def place(name, centre, turns):
    if name in SHARED:
        renderer,footprints = SHARED[name]
    else:
        model = MODELS[name]
        renderer,footprints = model.draw,(model.bounds,)
    orientation = FurniturePose(quarter_turns=turns)
    left,top,right,bottom = orientation.bounds((
        min(r[0] for r in footprints),min(r[1] for r in footprints),
        max(r[2] for r in footprints),max(r[3] for r in footprints),
    ))
    x,y = centre
    return Furniture(renderer,footprints,FurniturePose(x-(left+right)/2,y-(top+bottom)/2,turns))


def room_kind(room):
    title = ROOMS[room][0]
    district = ROOM_DISTRICTS[room]
    if title in SECONDARY:
        return SECONDARY[title]
    if district in {"Docks","Cemetery","Alleys","Riverside park","Chinatown"}:
        return {"Docks":"dock","Cemetery":"grave","Alleys":"alley",
                "Riverside park":"garden","Chinatown":"street"}[district]
    return "interior"


def _props(room):
    title = ROOMS[room][0]
    kind = room_kind(room)
    primary = next((catalogue[title] for catalogue in (OVERRIDES,LANDMARKS,SPECIFIC)
                    if title in catalogue),None)
    if primary is None:
        primary = (*KINDS[kind],"lamp")
    if title in MUSIC_ROOMS:
        primary = ("grand piano",*(item for item in primary if item!="piano"))
    return primary,ROOM_EXTRAS.get(title,KIND_EXTRAS.get(kind,()))


def _entrance_tiles(room):
    return {boundary_tile(room,direction,lateral)
            for direction in range(4) for lateral in exit_span(room,direction)}


def _required_tiles(room):
    required=_entrance_tiles(room)
    if room in EVIDENCE_TILES:
        required.add(EVIDENCE_TILES[room])
    if room==5 and not CASE:
        required.add(story_tile(room))
    return required


def reachable(room,barriers,start=None):
    cols,rows=dimensions(room)
    if start is None:
        start=min(_entrance_tiles(room),default=story_tile(room))
    seen={start}
    stack=[start]
    while stack:
        x,y=stack.pop()
        for direction,(dx,dy) in enumerate(STEP_DIRECTIONS):
            target=x+dx,y+dy
            if (0<=target[0]<cols and 0<=target[1]<rows and target not in seen
                    and not barriers.get(target,0)&(1<<direction)):
                seen.add(target)
                stack.append(target)
    return seen


def layout(room, door_posts):
    rng = Random(1934+room)
    required = _required_tiles(room)
    objects = []
    taken = list(door_posts)
    corner_slots = [(0.2,0.05,0),(7.65,.03,0),(.05,7.65,3),(7.8,7.7,2)]
    wall_slots = [(3.8,.10,0),(.08,4.4,3),(.32,2.5,3),(6.2,.12,0)]
    inside_slots = [(2.05,2.03,0),(6.23,2.4,3),(2.45,6.15,1),(6.47,6.15,2),
                    (4.1,1.62,0),(1.55,4.15,3),(7.17,4.08,1),(4.1,7.23,2)]
    rng.shuffle(corner_slots)
    rng.shuffle(wall_slots)
    rng.shuffle(inside_slots)
    primary,extras = _props(room)
    for index,name in enumerate((*primary,*extras)):
        # Keep tall storage against a wall, and give low furniture room to walk around.
        wall_first = name in {"files","safe","bottles","wardrobe","rack","bar","stage",
                              "locker","press","stairs","stair","awning","cabinet","lift","grand piano"}
        slots = wall_slots+corner_slots+inside_slots if wall_first else corner_slots+inside_slots+wall_slots
        if name in {"safe","locker","piano","press","switchboard","bar"}:
            slots = sorted(slots,key=lambda slot: slot[2] not in (0,3))
        # Extra choices give long pieces a chance to fit along another wall.
        slots = slots + [(x,y,turn) for x in (1.1,3.1,5.5,7.8)
                         for y in (1.15,3.1,5.55,7.82) for turn in (0,3,1,2)]
        for x,y,turn in slots:
            prop = place(name,(x,y),turn)
            left,top,right,bottom = prop.silhouette_bounds
            if min(left,top)<-1.49 or max(right,bottom)>9.45:
                continue
            if any(left<r+.23 and right>l-.23 and top<b+.23 and bottom>t-.23
                   for l,t,r,b in taken):
                continue
            barriers = room_barriers(room,(*taken,*prop.bounds))
            if not required <= reachable(room,barriers):
                continue
            objects.append((name,prop))
            taken.extend(prop.bounds)
            break
        else:
            if index<len(primary):
                raise ValueError(f"{name} does not fit in {ROOMS[room][0]}")
    return objects, room_barriers(room,taken)


def _street_floor(draw, kind, seed):
    green = kind in {"grave","garden","fountain"}
    colours = (
        ("#465544","#4c5d47","#39483e","#535f49") if green
        else ("#494b51","#55545d","#5e5860","#50545d")
    )
    rng = Random(seed)
    for row in range(round((TEXTURE_END+1.5)*2)):
        y = -1.5+row*.5
        x = -1.5
        while x < TEXTURE_END:
            end = min(TEXTURE_END,x+rng.choice((.56,.83,1.14,1.36)))
            shade = rng.choice(colours)
            _poly(draw,((x,y,0),(end,y,0),(end,y+.5,0),(x,y+.5,0)),
                  shade,None if green else "#373740")
            if green:
                gx,gy = (x+end)/2,y+.26
                _line3(draw,((gx,gy,0),(gx+.13,gy+.12,1)),"#677353")
            x = end


def _exterior_sky(draw,seed,dock):
    rng=Random(seed)
    for y in range(208):
        shade=min(y,145)
        draw.line((0,y,319,y),fill=(16+shade//15,19+shade//13,32+shade//10))
    if dock:
        draw.rectangle((0,123,319,207),fill="#283e4a")
        for _ in range(175):
            x,y=rng.uniform(-12,21),rng.uniform(-8,27)
            _line3(draw,((x,y,0),(x+rng.uniform(.21,.68),y,0)),
                   rng.choice(("#354c59","#334453","#3b515b")))
    # Each roof and window band follows the same axes as the playable floor.
    skyline=[]
    for axis in range(2):
        for n in range(13):
            along=n*1.57-7.5+rng.uniform(-.18,.18)
            across=-7.55+rng.uniform(-.9,.5)
            x,y=(along,across) if axis==0 else (across,along)
            skyline.append((x,y,rng.uniform(.80,1.42),rng.uniform(.84,1.55),rng.randrange(14,59)))
    for x,y,w,d,h in sorted(skyline,key=lambda item:point(item[0],item[1])[1]):
        a,b,c,e=(x,y),(x+w,y),(x+w,y+d),(x,y+d)
        for q,r,col in ((b,c,"#293142"),(e,c,"#33394b")):
            _poly(draw,((*q,0),(*r,0),(*r,h),(*q,h)),col,"#242738")
            for level in range(6,h-4,7):
                for u in (.28,.63):
                    if rng.randrange(4)==0:
                        continue
                    dx,dy=r[0]-q[0],r[1]-q[1]
                    left=(q[0]+dx*u,q[1]+dy*u)
                    right=(left[0]+dx*.13,left[1]+dy*.13)
                    _poly(draw,((*left,level),(*right,level),(*right,level+2),(*left,level+2)),
                          rng.choice(("#8e715c","#a98664","#74677a")),None)
        _poly(draw,((*a,h),(*b,h),(*c,h),(*e,h)),"#414252","#2d3041")


def _interior_floor(draw, district, room):
    if district in {"St. Mary's Hospital","Bank","City hall","Courthouse","Police station"}:
        colours = ("#858982","#697475")
        for y in range(14):
            for x in range(14):
                left,top = x-1.5,y-1.5
                _poly(draw,((left,top,0),(left+1,top,0),(left+1,top+1,0),(left,top+1,0)),
                      colours[(x+y)%2],"#4d5052")
    elif district in {"Factory","Warehouse district","Riverton Post","Docks"}:
        colours = ("#555964","#62636a","#575861")
        for y in range(7):
            top,bottom = y*2-1.5,min(y*2+.5,TEXTURE_END)
            for x in range(7):
                left,right = x*2-1.5,min(x*2+.5,TEXTURE_END)
                _poly(draw,((left,top,0),(right,top,0),(right,bottom,0),(left,bottom,0)),
                      colours[(x+2*y)%3],"#3d3c4a")
                _line3(draw,((left+.22,top+.21,0),(left+.48,top+.21,0)),"#696a70")
    else:
        _tile_floor(draw)
    if district in {"Grand Hotel","Mansion","The Lounge"} and room%2:
        for inset,colour in ((0,"#a67b58"),(.15,"#603947"),(.36,"#68404d")):
            x0,y0,x1,y1 = 2+inset,2.75+inset,6.25-inset,6.40-inset
            _poly(draw,((x0,y0,1),(x1,y0,1),(x1,y1,1),(x0,y1,1)),colour,None)


def _pier_floor(draw):
    shades = ("#6f6553","#695a4e","#775f4f","#887262")
    for n in range(round((TEXTURE_END+1.5)*2)):
        y0,y1 = -1.5+n*.5,-1+n*.5
        seam = (2.35,4.25,6.55)[n%3]
        for i,(x0,x1) in enumerate(((-1.5,seam),(seam,TEXTURE_END))):
            _poly(draw,((x0,y0,0),(x1,y0,0),(x1,y1,0),(x0,y1,0)),
                  shades[(n+i)%len(shades)],"#49444a")
            for x in (x0+.12,x1-.12):
                _line3(draw,((x,(y0+y1)/2,0),(x+.06,(y0+y1)/2,0)),"#a99b80")


def _window(draw, room, exterior=False):
    # Window bays must leave a gap between the frames and every doorway.
    for direction in (3,1) if room%2 else (1,3):
        opening = _doorway(room,direction) if ROOMS[room][1][direction]>=0 else None
        end=floor_bounds(room)[3 if direction==1 else 2]
        for low in (1.0,5.75):
            high = low+1.9
            if high>end-.08:
                continue
            if opening and low < opening[1]+.55 and high > opening[0]-.55:
                continue

            def wall(t,z):
                return (-1.5,t,z) if direction==1 else (t,-1.5,z)

            glass,trim,mullion,reflection=("#141d2d","#514451","#373645","#41465a") if exterior else (
                "#222d44","#977452","#806d60","#ca9967")
            _poly(draw,(wall(low,42),wall(high,42),wall(high,73),wall(low,73)),glass,trim,2)
            middle = (low+high)/2
            _line3(draw,(wall(middle,43),wall(middle,72)),mullion)
            _line3(draw,(wall(low,56),wall(high,56)),mullion)
            for t,z in ((low+.37,48),(middle+.39,51),(middle+.53,63)):
                _line3(draw,(wall(t,z),wall(t+.07,z+3)),reflection)
            return


def _room_sign(draw, title):
    font = game_font(10)
    w = round(draw.textlength(title, font=font))+14
    x = (WIDTH-w)//2
    draw.rectangle((x,6,x+w,20),fill="#221d27",outline="#83664d")
    draw.text((x+7,7),title,fill="#d7bd9d",font=font)


@lru_cache(maxsize=2)
def render_venue(room):
    title = ROOMS[room][0]
    district = SCENES.index(ROOM_DISTRICTS[room])
    variant = ROOM_VARIANTS[room]
    kind = room_kind(room)
    outside = kind in OPEN_AIR or title in OPEN_ROOMS
    image = Image.new("RGBA",(WIDTH,FLOOR_HEIGHT),"#181824")
    depth = Image.new("L",(WIDTH,HEIGHT))
    draw = ImageDraw.Draw(image)
    if outside:
        _exterior_sky(draw,1934+district,kind=="dock")
    if outside:
        if kind=="dock":
            _pier_floor(draw)
        else:
            _street_floor(draw,kind,room)
    else:
        _interior_floor(draw,ROOM_DISTRICTS[room],room)
    posts = []
    if not outside:
        _walls(draw,WALLS[(district+variant)%len(WALLS)])
        _window(draw,room)
        _draw_doorways(room,image,depth,foreground=False)
        # Capture the visible foreground frames separately, then composite
        # exactly their masked pixels in front of the assembled furniture.
        frames = Image.new("RGBA",image.size)
        frame_depth = Image.new("L",depth.size)
        posts = _draw_doorways(room,frames,frame_depth,foreground=True)
    props, barriers = layout(room,posts)
    for _,item in sorted(props,key=lambda pair: point(*pair[1].silhouette_bounds[2:])[1]):
        _draw_furniture(image,depth,item.draw,item.silhouette_bounds)
    if not outside:
        depth.paste(frame_depth,(0,0), frame_depth.point(lambda value: 255 if value else 0))
        image.alpha_composite(frames)
    _room_sign(draw,title.upper())
    return image.convert("RGB"),barriers,depth
