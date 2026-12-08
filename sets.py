"""Cutaway sets for secondary rooms. Artwork and collision share floor geometry."""
from functools import lru_cache
from random import Random

from PIL import Image, ImageDraw, ImageFont

from rooms import ROOMS, ROOM_DISTRICTS, SCENES, exit_span

# These props are placed by purpose, so a room never inherits unrelated scenery
# from a crop of its district's main illustration.
KINDS = {
    "stairs": ("stair", "banister", "lamp"),
    "hall": ("bench", "wardrobe", "lamp"),
    "porter": ("desk", "bell", "cabinet"),
    "phone": ("switchboard", "desk", "lamp"),
    "records": ("files", "desk", "files"),
    "press": ("press", "papers", "desk"),
    "vault": ("safe", "chest", "desk"),
    "booth": ("sofa", "table", "lamp"),
    "bar": ("bar", "stool", "bottles"),
    "kitchen": ("range", "sink", "table"),
    "stock": ("crate", "rack", "crate"),
    "cellar": ("barrel", "rack", "barrel"),
    "club": ("piano", "stage", "lamp"),
    "dressing": ("mirror", "wardrobe", "stool"),
    "cards": ("cards", "chair", "sofa"),
    "dock": ("crate", "rope", "barrel"),
    "machine": ("machine", "machine", "crate"),
    "boiler": ("boiler", "pipe", "crate"),
    "garden": ("tree", "bench", "flowers"),
    "grave": ("grave", "grave", "tree"),
    "chapel": ("pew", "lectern", "lamp"),
    "shed": ("rack", "crate", "bench"),
    "gallery": ("painting", "bench", "lamp"),
    "theatre": ("stage", "pew", "lamp"),
    "ticket": ("counter", "cabinet", "lamp"),
    "projector": ("projector", "reels", "bench"),
    "alley": ("brick", "bin", "lamp"),
    "home": ("bed", "wardrobe", "lamp"),
    "parlour": ("sofa", "table", "radio"),
    "jail": ("bars", "bed", "bench"),
    "civic": ("counter", "files", "desk"),
    "meeting": ("table", "chair", "lectern"),
    "fountain": ("fountain", "flowers", "bench"),
    "hotel": ("desk", "bell", "sofa"),
    "lift": ("lift", "bench", "lamp"),
    "bank": ("counter", "safe", "desk"),
    "court": ("lectern", "pew", "bars"),
    "locker": ("locker", "crate", "rack"),
    "ward": ("bed", "screen", "cabinet"),
    "pharmacy": ("bottles", "counter", "cabinet"),
    "photo": ("camera", "reels", "sink"),
    "shop": ("counter", "bottles", "rack"),
    "street": ("lamp", "brick", "bin"),
}

SECONDARY = {
    "Records room":"records", "Switchboard":"phone", "Press archive":"records",
    "Voss's strongroom":"vault", "Street entrance":"street",
    "Building stair":"stairs", "Night porter":"porter", "Office landing":"hall", "Back passage":"hall",
    "Private booth":"booth", "Anchor cloakroom":"dressing", "Anchor cellar":"cellar",
    "Public bar":"bar", "Bottle store":"stock", "Lantern kitchen":"kitchen",
    "Bandstand":"club", "Blue Note office":"porter", "Green room":"dressing",
    "Red salon":"booth", "Card room":"cards", "Lounge corridor":"hall",
    "Pier lookout":"dock", "Customs desk":"civic", "Ferry ramp":"dock", "Net loft":"stock",
    "Machine floor":"machine", "Foreman office":"porter", "Boiler room":"boiler",
    "Iron gates":"grave", "Chapel walk":"chapel", "Caretaker shed":"shed",
    "Grand stair":"stairs", "Picture gallery":"gallery", "East terrace":"garden",
    "Box office":"ticket", "Orchestra pit":"theatre", "Costume room":"dressing", "Projection booth":"projector",
    "Coal passage":"alley", "Fire escape":"stairs", "Blind court":"alley",
    "Front parlour":"parlour", "Boarding room":"home", "Landlady kitchen":"kitchen",
    "Booking desk":"civic", "Holding cells":"jail", "Watch room":"porter",
    "Permit counter":"civic", "Council chamber":"meeting", "Survey room":"records",
    "Bandstand walk":"garden", "Gazebo":"garden", "Fountain terrace":"fountain",
    "Bell desk":"hotel", "Palm court":"garden", "Room 104":"home", "Service lift":"lift",
    "Teller gallery":"bank", "Manager office":"records", "Deposit hall":"vault",
    "Clerk desk":"civic", "Courtroom":"court", "Juror hall":"meeting",
    "Packing floor":"stock", "Dispatch office":"porter", "Locker 17":"locker", "Crate yard":"dock",
    "Receiving ward":"ward", "Nurses station":"civic", "Night pharmacy":"pharmacy",
    "City desk":"porter", "Photo lab":"photo", "Print floor":"press", "Copy room":"records",
    "Lantern court":"street", "Herbalist shop":"shop", "Tea house":"booth", "Night market":"shop",
}


SPECIFIC = {
    "Gazebo": ("gazebo", "bench", "flowers"),
    "Iron gates": ("bars", "grave", "tree"),
    "Ferry ramp": ("ramp", "rope", "crate"),
    "Net loft": ("rack", "rope", "crate"),
    "Night market": ("awning", "counter", "crate"),
    "Costume room": ("wardrobe", "mirror", "stool"),
    "Chapel walk": ("pew", "lectern", "lamp"),
    "Permit counter": ("counter", "files", "desk"),
}

FLOORS = (
    ("#59382d","#684339","#754b3c"), ("#283c45","#304853","#3c4f57"),
    ("#4b372d","#563e32","#674936"), ("#383247","#483a50","#514152")
)
OUTDOOR_SETS = {"garden","grave","dock","street","alley"}
NARROW = {"lamp","stool","chair","tree","pipe","rope","flowers","bell"}
HEIGHTS = {
    "stair":30,"banister":22,"files":31,"switchboard":36,"cabinet":32,"wardrobe":34,
    "safe":34,"locker":34,"lift":39,"rack":31,"mirror":32,"bars":34,"tree":38,
    "lamp":32,"painting":28,"brick":20,"stage":8,"bed":12,"sofa":16,
}


def project(x, y, z=0):
    return round(160+14*(x-y)), round(159+5*(x+y-8)-z)


def shade(c, factor):
    return tuple(min(255, round(int(c[i:i+2],16)*factor)) for i in (1,3,5))


def draw_feature(draw, mask, x, y, prop, height, rng):
    px,py=project(x,y)
    near=py+4
    def line(points,color,width=1):
        draw.line(points,fill=color,width=width)
        mask.line(points,fill=near,width=width)
    def polygon(points,color,outline=None):
        draw.polygon(points,fill=color,outline=outline)
        mask.polygon(points,fill=near)

    if prop=="stair":
        for k in range(8):
            u=x+.78-.18*k
            h=4+k*4
            polygon([project(u,y-.55,h),project(u-.20,y-.55,h),
                     project(u-.20,y+.55,h),project(u,y+.55,h)],
                    "#9e684c","#503643")
            polygon([project(u,y-.55,h),project(u,y+.55,h),
                     project(u,y+.55,h-4),project(u,y-.55,h-4)],"#604238")
        line([project(x-.75,y+.59,42),project(x+.80,y+.59,14)],"#caa26d",2)
        for j,h in ((-.70,40),(-.20,30),(.35,20),(.69,13)):
            line([project(x+j,y+.59,h),project(x+j,y+.59,h-12)],"#776052",2)
    elif prop=="ramp":
        polygon([project(x-.85,y-.5,7),project(x+.85,y-.5),
                 project(x+.85,y+.5),project(x-.85,y+.5,7)],"#9b7051","#3a343c")
        for j in range(8):
            u=x-.75+j*.2
            h=round((x+.8-u)*4)
            line([project(u,y-.48,h),project(u,y+.48,h)],"#4e3e3d")
    elif prop=="gazebo":
        for u,v in ((x-.8,y-.65),(x+.8,y-.65),(x+.8,y+.65),(x-.8,y+.65)):
            line([project(u,v),project(u,v,36)],"#d3b890",2)
        base=[project(u,v,36) for u,v in ((x-.85,y-.7),(x+.85,y-.7),(x+.85,y+.7),(x-.85,y+.7))]
        peak=project(x,y,50)
        for j,c in enumerate(("#835d5b","#a16d64","#704e57","#956660")):
            polygon([base[j],base[(j+1)%4],peak],c,"#3c3544")
    elif prop=="awning":
        for u in (x-.8,x+.8):
            line([project(u,y+.55),project(u,y+.55,28)],"#af8059",2)
        for j in range(8):
            u=x-.8+j*.2
            polygon([project(u,y-.7,37),project(u+.2,y-.7,37),
                     project(u+.2,y+.55,28),project(u,y+.55,28)],
                    "#b65954" if j%2 else "#d6ad77")
    elif prop=="bars":
        for offset in (-.8,-.4,0,.4,.8):
            line([project(x+offset,y,0),project(x+offset,y,40)],"#a6a1a3",3)
        for h in (6,34,39):
            line([project(x-.87,y,h),project(x+.87,y,h)],"#5d545d",3)
    elif prop=="tree":
        line([(px,py),(px,py-28)],"#664435",5)
        for j in range(16):
            ox,oy=rng.randrange(-12,13),rng.randrange(-43,-24)
            r=rng.randrange(4,8)
            coords=(px+ox-r,py+oy-r,px+ox+r,py+oy+r)
            draw.ellipse(coords,fill=rng.choice(("#486249","#626e4b","#8c8754","#3a5549")),outline="#293743")
            mask.ellipse(coords,fill=near)
    elif prop=="lamp":
        line([(px,py-1),(px,py-30)],"#bc935e",2)
        polygon([(px-6,py-29),(px+6,py-29),(px+4,py-36),(px-4,py-36)],"#db9b54","#725342")
        line([(px-5,py-29),(px+5,py-29)],"#f2d795",2)
        line([(px-4,py-1),(px+4,py-1)],"#b08452",2)
    elif prop=="rope":
        for r in (5,7,9):
            coords=(px-r,py-r//2,px+r,py+r//2)
            draw.ellipse(coords,outline="#d6aa6f",width=1)
            mask.ellipse(coords,outline=near,width=1)
    elif prop=="stool":
        for k in (-5,5):
            line([(px+k,py),(px+k//2,py-13)],"#80634a",2)
        coords=(px-7,py-17,px+7,py-10)
        draw.ellipse(coords,fill="#9b4e55",outline="#d5a472")
        mask.ellipse(coords,fill=near)
    else:
        line([(px,py),(px,py-height),(px+8,py-height)],"#ad7658",4)


@lru_cache(maxsize=8)
def render(index):
    title, exits, _, _ = ROOMS[index]
    kind = SECONDARY[title]
    district = SCENES.index(ROOM_DISTRICTS[index])
    rng = Random(1934+index)
    colors = FLOORS[district%len(FLOORS)]
    image = Image.new("RGB",(320,208),"#161423")
    draw = ImageDraw.Draw(image)
    for y in range(208):
        draw.line((0,y,319,y),fill=(15+y//19,13+y//26,24+y//28))
    for _ in range(75):
        x,y=rng.randrange(320),rng.randrange(110,205)
        draw.point((x,y),fill=(31,25,35))
    floor = [project(x,y) for x,y in ((-.45,-.45),(8.45,-.45),(8.45,8.45),(-.45,8.45))]
    draw.polygon(floor,fill=colors[0],outline="#b58b62")
    for x in range(9):
        for y in range(9):
            quad=[project(a,b) for a,b in ((x-.47,y-.47),(x+.47,y-.47),(x+.47,y+.47),(x-.47,y+.47))]
            color=colors[(x+y+(x//3 if kind in OUTDOOR_SETS else 0))%3]
            draw.polygon(quad,fill=color,outline=colors[0])
            for _ in range(5):
                px,py=project(x+rng.uniform(-.38,.38),y+rng.uniform(-.35,.35))
                draw.line((px,py,px+2,py+1),fill=shade(color,rng.choice((.85,1.15,1.27))))
    # Rear haze and warm reflected light accentuate the cutaway instead of
    # obscuring the floor seams that indicate the two movement axes.
    wall = "#4c4145" if kind in OUTDOOR_SETS else ("#554050","#453b4e","#45474d")[district%3]
    for axis in (0,1):
        for i in range(9):
            def edge(t,z):
                return project(-.47,t,z) if axis else project(t,-.47,z)
            if i in exit_span(index, 1 if axis else 3):
                draw.line((edge(i-.46,0),edge(i+.46,0)),fill="#e3ad62",width=2)
                continue
            draw.polygon([edge(i-.47,0),edge(i+.47,0),edge(i+.47,61),edge(i-.47,61)],
                         fill=shade(wall,.8 if axis else 1),outline="#292332")
            draw.line((edge(i-.45,8),edge(i+.45,8)),fill="#955e48")
            draw.line((edge(i-.45,60),edge(i+.45,60)),fill="#b47e57")
            for h in (12,18,24,30,36,42,48,54):
                draw.line((edge(i-.43,h),edge(i+.43,h)),fill=shade(wall,.9))
            if i in (2,6):
                draw.polygon([edge(i-.36,12),edge(i+.36,12),edge(i+.36,46),edge(i-.36,46)],
                             fill="#24293d",outline="#bd945d")
                draw.line((edge(i,13),edge(i,45)),fill="#61708a")
                draw.line((edge(i-.31,18),edge(i+.31,18)),fill="#61708a")
            for _ in range(10):
                x0,y0=edge(i+rng.uniform(-.4,.4),rng.randrange(6,58))
                draw.point((x0,y0), fill=shade(wall,rng.choice((.7,1.15,1.3))))
            if i in (1,7):
                px,py=edge(i,38)
                draw.ellipse((px-4,py-5,px+4,py+5),fill="#b9824b")
                draw.ellipse((px-2,py-4,px+2,py+3),fill="#ffd28b")
    depth=Image.new("L",image.size)
    masks=ImageDraw.Draw(depth)
    cells=[(2,2),(6,1),(2,6),(6,6),(1,4)] if index%2 else [(1,2),(5,2),(6,6),(1,6),(3,1)]
    fittings = SPECIFIC.get(title, KINDS[kind])
    props=list(zip(cells,(*fittings, "lamp", fittings[1])))
    blocks=[]
    for (x,y),prop in sorted(props,key=lambda p:sum(p[0])):
        half=.27 if prop in NARROW else .48
        height=HEIGHTS.get(prop,18)
        long=.80 if prop in {"bed","sofa","pew","stairs","stair","bar","stage","desk","counter","table"} else half
        corner=((x-long,y-half),(x+long,y-half),(x+long,y+half),(x-long,y+half))
        if prop in {"stair","bars","tree","lamp","stool","pipe","rope","ramp","gazebo","awning"}:
            draw_feature(draw,masks,x,y,prop,height,rng)
            blocks.append((x,y))
            continue
        b=[project(*p) for p in corner]
        t=[project(*p,height) for p in corner]
        face=[t[1],t[2],b[2],b[1]]
        side=[t[2],t[3],b[3],b[2]]
        color=("#8d5441" if prop in {"desk","table","chair","stool","bar","counter","pew","rack"}
               else "#596777" if prop in {"safe","files","locker","machine","boiler","switchboard","press","range","sink"}
               else "#76604e")
        draw.polygon(face,fill=shade(color,.74),outline="#2d2330")
        draw.polygon(side,fill=shade(color,.88),outline="#352934")
        draw.polygon(t,fill=shade(color,1.13),outline=shade(color,1.32))
        near=max(p[1] for p in b)
        for poly in (face,side,t):
            masks.polygon(poly,fill=near)
        px,py=project(x,y,height)
        # Silhouettes and surface fixtures make the room's function recognizable.
        if prop in {"files","locker","safe","cabinet","switchboard","bar","bottles","rack","press","machine"}:
            for h in range(5,height,5):
                p1=project(x+half,y-.34,h)
                p2=project(x+half,y+.34,h)
                draw.line((p1,p2),fill="#302737")
                cx,cy=project(x+half,y,h+1)
                draw.line((cx-2,cy,cx+1,cy+1),fill="#d0aa74")
            if prop in {"switchboard","machine","press"}:
                for ox,oy in ((-4,0),(0,-2),(3,0)):
                    draw.ellipse((px+ox-2,py+oy-2,px+ox+2,py+oy+2),fill="#e8ba88")
        if prop in {"desk","counter","papers","lectern","press","table","cards","bed"}:
            draw.polygon([(px-5,py),(px,py-3),(px+6,py),(px+1,py+3)],fill="#e9d5ad")
            draw.line((px-2,py,px+3,py+1),fill="#755663")
        if prop in {"lamp","bell","piano","radio","camera","projector","reels","machine","flowers"}:
            r=4 if prop in NARROW else 5
            draw.ellipse((px-r,py-r,px+r,py+r),fill="#ebad61" if prop=="lamp" else "#5d4f6a",outline="#ddc092")
            masks.ellipse((px-r,py-r,px+r,py+r),fill=near)
        if prop in {"tree","flowers","fountain"}:
            for dx,dy in ((-6,2),(3,-3),(0,-6),(5,3)):
                draw.ellipse((px+dx-5,py+dy-4,px+dx+5,py+dy+4),fill=rng.choice(("#48664a","#576e47","#939562")))
                masks.ellipse((px+dx-5,py+dy-4,px+dx+5,py+dy+4),fill=near)
        if prop in {"bed","sofa","screen","stage"}:
            draw.polygon([(px-8,py),(px,py-5),(px+8,py),(px,py+5)],fill="#975967")
        if prop in {"range","sink","camera","radio","projector","press"}:
            for dx in (-4,3):
                draw.ellipse((px+dx-3,py-3,px+dx+3,py+2),
                             fill="#322c3b",outline="#d8b888")
            draw.line((px-5,py+1,px+5,py+1),fill="#756c72")
        if prop in {"safe","locker","lift"}:
            a=project(x+half,y,height*.50)
            rad=7 if prop=="safe" else 4
            draw.ellipse((a[0]-rad,a[1]-rad,a[0]+rad,a[1]+rad),fill="#2e2936",outline="#e6be7d",width=2)
            draw.line((a[0]-3,a[1],a[0]+3,a[1]),fill="#eed499",width=2)
        if prop in {"bottles","bar","rack","cabinet","switchboard"}:
            for h in range(8,height,7):
                for j in range(5):
                    a,b=project(x+half,y-.36+j*.18,h)
                    if prop=="switchboard":
                        draw.ellipse((a-1,b-1,a+1,b+1),fill="#f0cc82" if (j+h)%3 else "#af5a53")
                    else:
                        draw.line((a,b-4,a,b),fill=rng.choice(("#8ba28b","#dc9047","#b86a5e","#90a3ad")),width=2)
                        draw.point((a,b-5),fill="#e2c893")
        if prop in {"grave","boiler","barrel","fountain"}:
            draw.arc((px-6,py-5,px+6,py+5),180,360,fill="#e6b58b",width=2)
        blocks.append((x,y))
    # A diegetic plaque helps distinguish different wings of the same venue.
    font=ImageFont.load_default(size=9)
    plaque=title.upper()
    w=int(draw.textlength(plaque,font=font))+12
    draw.rectangle((160-w//2,19,160+w//2,34),fill="#211927",outline="#936b54")
    draw.text((160-w//2+6,20),plaque,font=font,fill="#dcbc8c")
    return image, depth, blocks
