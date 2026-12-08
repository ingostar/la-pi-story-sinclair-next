"""Fifty original collectible leads and their pocket-sized illustrations."""
from functools import lru_cache

from PIL import Image, ImageDraw

# A specific object, a note for collecting it, and an illustrated shape.
ITEMS=(
    ("Nora's statement","Nora named Voss as the paymaster.","letter"),
    ("Payoff ledger","The ledger lists Voss's bribes.","ledger"),
    ("Cabinet contract","Voss signed the shipping contract.","contract"),
    ("Hotel register","The register gives Voss's alias.","register"),
    ("Parcel ticket","The parcel ticket points to the docks.","ticket"),
    ("Customs stamp","The stamp matches a forged permit.","stamp"),
    ("Brass key","The brass key opens Locker 17.","key"),
    ("Smuggling manifest","The manifest ties Voss to the cargo.","manifest"),
    ("Telephone slip","A midnight call came from the docks.","telephone"),
    ("Photograph","Voss is pictured beside the ferry ramp.","photo"),
    ("Cafe matchbook","The club number is inside the cover.","matches"),
    ("Train timetable","The late train has been circled.","timetable"),
    ("Torn page","The missing name begins with a V.","page"),
    ("Cab receipt","A cab took Nora to the riverside.","receipt"),
    ("Black glove","Grease on the glove matches the lift.","glove"),
    ("Watch fob","The fob bears the hotel crest.","fob"),
    ("Calling card","Voss used this card to introduce himself.","card"),
    ("Bottle label","The label hides a customs number.","bottle"),
    ("Club token","This token paid for the private booth.","token"),
    ("Piano program","A tune is marked as the signal.","program"),
    ("Telegram","A wire orders a shipment held overnight.","wire"),
    ("Locker tag","Someone filed off the locker number.","tag"),
    ("Ring","A crest links the ring to the mansion.","ring"),
    ("Train ticket","The last leg was bought under an alias.","rail"),
    ("Pocket watch","The watch stopped just before midnight.","watch"),
    ("Pipe","The pipe smells of dockside tobacco.","pipe"),
    ("Cufflink","The cufflink matches the one in the photo.","cuff"),
    ("Wax seal","The wax carries a private office crest.","wax"),
    ("Ribbon","Nora tied a note to this red ribbon.","ribbon"),
    ("Map fragment","The sketch shows a route under the bridge.","map"),
    ("Signal flag","A blue flag signalled the waiting boat.","flag"),
    ("Ferry pass","The pass was issued for a single crossing.","pass"),
    ("Crate stencil","This mark appears on two missing crates.","stencil"),
    ("Film reel","The reel records a late delivery.","reel"),
    ("Camera negative","The negative shows a second driver.","negative"),
    ("Postcard","The note on the back gives a meeting time.","postcard"),
    ("Bank draft","Funds were drawn under a false name.","draft"),
    ("Silver coin","The coin was a recognition signal.","coin"),
    ("Court summons","The hearing was moved without notice.","summons"),
    ("Hotel room key","A second key was cut for Room 104.","hotelkey"),
    ("Appointment book","A meeting with Voss was crossed out.","agenda"),
    ("Paint chip","The paint matches the warehouse door.","chip"),
    ("Railway pin","The pin belongs to a baggage clerk.","pin"),
    ("Lost button","Thread still clings to the coat button.","button"),
    ("Pocket compass","A dock number is engraved on the compass.","compass"),
    ("Pharmacy label","The prescription uses an alias.","rx"),
    ("Press galley","The editor struck Voss from the story.","galley"),
    ("Market tally","The stall recorded a payment at closing.","tally"),
    ("Hearing transcript","A witness confirms Nora's description.","transcript"),
    ("Coded notebook","The code reveals a warehouse address.","code"),
)
ICONS=(*[item[2] for item in ITEMS],"falcon","parcel")
ORIGINAL_ROOMS=("Records room","Press archive","Voss's strongroom","Grand Hotel",
                "Customs desk","Permit counter","Brass Anchor","Locker 17")
LOCKS=("None","Pistol","Brass key")


def defaults(entries):
    original={row["source"]:row["id"] for row in entries}
    chosen=[original.get(name) for name in ORIGINAL_ROOMS]
    excluded=(*chosen,0,5)
    unused=[row["id"] for row in entries if row["id"] not in excluded]
    # Spread the extra leads over the whole itinerary.
    if len(unused)>42:
        unused=[unused[i*len(unused)//42] for i in range(42)]
    chosen.extend(unused)
    return [{"id":i,"name":name,"note":note,"icon":icon,"room":chosen[i] if i<len(chosen) else None,
             "tile":None,"required":i<8,"lock":("Pistol" if i==2 else "Brass key" if i==7 else "None")}
            for i,(name,note,icon) in enumerate(ITEMS)]


def graphic(name):
    from pixel_assets import artwork
    return artwork(f"clue/{name}",_graphic(name))


@lru_cache(maxsize=64)
def _graphic(name):
    i=ICONS.index(name)
    image=Image.new("RGBA",(24,24))
    d=ImageDraw.Draw(image)
    outline="#332834"
    accent=("#ad6151","#708b81","#6999b0","#b5a66b","#916d9a","#b77b55")[i%6]
    gold="#efd494"
    cream="#e7d4b1"
    ink="#554451"
    def box(coords,fill):
        d.rectangle(coords,fill=fill,outline=outline)
    def paper(pattern):
        d.polygon(((4,8),(15,4),(21,11),(11,18)),fill=cream,outline=outline)
        d.line(((5,14),(11,19),(21,12)),fill="#9e795f")
        for n in range(3):
            d.line(((8+n,9+n),(14+n,7+n)),fill=accent if n==pattern else ink)
    def booklet():
        d.polygon(((4,9),(15,4),(20,9),(9,15)),fill=accent,outline=outline)
        d.polygon(((4,9),(9,15),(9,18),(4,12)),fill="#654f55",outline=outline)
        d.line(((10,16),(20,11)),fill=cream)
        d.line(((8,10),(14,7)),fill=gold,width=1)
    def disk(face,mark):
        d.ellipse((6,6,18,18),fill=face,outline=outline,width=2)
        d.arc((8,8,16,16),155,330,fill=gold)
        d.line(mark,fill=ink,width=2)
    def key(hotel):
        d.ellipse((4,6,11,13),fill=gold,outline=outline,width=2)
        d.line(((10,12),(18,17),(19,15)),fill=gold,width=2)
        d.point((16,17),fill="#d6a451")
        if hotel:
            box((4,10,9,16),accent)
    if name=="falcon":
        d.polygon(((6,18),(10,15),(9,11),(11,6),(15,4),(20,6),(16,8),
                   (15,13),(14,16),(18,18)),fill="#504458",outline=outline)
        d.line(((12,7),(11,10),(12,14),(9,16)),fill="#8a7c92",width=2)
        d.point((16,6),fill=gold)
        box((5,18,19,21),"#665055")
    elif name=="parcel":
        d.polygon(((3,10),(15,5),(22,10),(21,16),(10,21),(3,16)),fill="#c29b6d",outline=outline)
        d.line(((7,8),(14,13),(14,19)),fill=cream,width=2)
        d.line(((4,14),(10,17),(21,12)),fill=cream)
    elif name in {"key","hotelkey"}:
        key(name=="hotelkey")
    elif name in {"watch","fob","coin","token","button","compass","reel","ring","cuff","pin"}:
        marks={
            "watch":((12,8),(12,12),(15,13)), "fob":((11,8),(14,12),(10,15)),
            "coin":((11,9),(14,9),(10,15),(14,15)), "token":((9,10),(15,14)),
            "button":((10,10),(10,14),(14,14),(14,10)), "compass":((10,15),(14,8)),
            "reel":((9,9),(15,10),(12,15),(9,9)), "ring":((10,9),(14,9),(14,14),(10,14),(10,9)),
            "cuff":((10,8),(15,12),(10,15)), "pin":((12,9),(12,15)),
        }
        disk(gold if name in {"coin","ring","watch"} else accent,marks[name])
        if name in {"watch","fob","pin"}:
            d.line(((12,6),(14,3),(16,5)),fill=gold,width=2)
        if name=="reel":
            for x,y in ((9,10),(13,9),(14,13),(10,14)):
                d.rectangle((x,y,x+1,y+1),fill=outline)
        elif name=="ring":
            d.ellipse((9,9,15,15),fill=(0,0,0,0),outline=outline)
            box((10,4,14,8),accent)
        elif name=="compass":
            d.line(((10,15),(14,8)),fill="#d57a62",width=2)
        elif name=="cuff":
            d.line(((16,14),(21,17)),fill=gold,width=3)
    elif name in {"ledger","register","program","agenda","code","matches"}:
        booklet()
        if name=="matches":
            d.line(((15,6),(16,3),(18,3)),fill="#df9870")
        elif name=="code":
            d.line(((8,12),(12,10),(14,11),(17,9)),fill=gold)
            box((15,8,19,11),"#8a6251")
        elif name=="ledger":
            d.line(((6,9),(10,12),(10,16)),fill="#8e674b",width=2)
        elif name=="register":
            box((10,7,17,11),cream)
        elif name=="agenda":
            d.line(((14,10),(17,14)),fill="#ad6151",width=2)
        elif name=="program":
            d.ellipse((10,8,13,11),fill=gold)
            d.line(((13,9),(13,6)),fill=gold)
    elif name in {"photo","negative","postcard"}:
        paper(0)
        box((8,7,16,13),accent)
        d.polygon(((9,12),(12,8),(15,12)),fill=gold if name!="negative" else outline)
        if name=="negative":
            for x in range(9,16,2):
                d.point((x,7),fill=cream)
    elif name=="stamp":
        box((5,14,18,18),accent)
        box((9,7,14,14),gold)
        d.ellipse((7,4,16,10),fill=gold,outline=outline)
    elif name=="glove":
        d.polygon(((5,11),(7,9),(9,11),(10,5),(12,5),(13,8),(15,6),(16,8),
                   (19,8),(17,14),(15,17),(9,18)),fill="#686578",outline=outline)
        d.line(((8,14),(12,18)),fill=accent,width=2)
    elif name=="pipe":
        d.line(((6,9),(7,16),(16,16),(21,10)),fill="#392b36",width=4)
        d.line(((6,8),(8,14),(16,14),(20,9)),fill="#9d6a4b",width=2)
    elif name=="bottle":
        box((8,8,16,19),accent)
        box((10,4,14,9),gold)
        box((9,12,15,16),cream)
    elif name in {"flag","ribbon","tag","chip","wax","stencil"}:
        if name=="flag":
            d.line(((6,5),(4,20)),fill=gold,width=2)
            d.polygon(((7,5),(20,9),(15,12),(5,9)),fill=accent,outline=outline)
        elif name=="ribbon":
            d.line(((5,16),(8,8),(14,6),(19,12),(16,17),(11,13)),fill=accent,width=4)
        elif name=="wax":
            disk(accent,((10,13),(13,9),(15,14)))
            d.line(((14,16),(17,20)),fill=accent,width=2)
        else:
            d.polygon(((5,8),(15,5),(20,12),(11,18),(5,14)),fill=accent,outline=outline)
            if name=="tag":
                d.ellipse((6,10,9,13),fill=outline)
                d.line(((8,11),(4,8),(3,9)),fill=gold)
            elif name=="chip":
                d.line(((6,13),(9,9),(13,10),(16,7),(19,11)),fill="#7baf9d",width=3)
            else:
                d.line(((8,13),(13,8),(16,13),(12,14)),fill=gold,width=2)
    elif name=="telephone":
        box((6,12,18,17),accent)
        d.arc((5,5,19,16),180,360,fill=ink,width=4)
        d.ellipse((10,12,14,15),fill=gold)
    else:
        # Each paper has its own silhouette and printed or handwritten marks.
        shapes={
            "letter":((3,8),(16,5),(21,11),(8,17)),
            "contract":((4,6),(15,3),(21,13),(10,20)),
            "ticket":((3,10),(14,5),(20,9),(18,12),(21,14),(9,19)),
            "manifest":((3,7),(16,4),(22,13),(9,20)),
            "timetable":((4,7),(14,4),(20,12),(10,20)),
            "page":((4,7),(16,4),(20,12),(17,13),(18,16),(13,15),(10,19),(9,16),(7,17)),
            "receipt":((6,6),(13,4),(19,17),(14,21),(12,19),(10,20)),
            "card":((4,9),(16,5),(20,12),(8,17)),
            "wire":((4,7),(15,4),(22,11),(10,19)),
            "rail":((4,10),(8,8),(10,9),(12,6),(19,8),(20,14),(8,19)),
            "map":((3,8),(9,6),(14,7),(19,4),(22,14),(16,18),(10,17),(6,20)),
            "pass":((4,8),(17,5),(21,11),(19,15),(9,18),(5,14)),
            "draft":((3,8),(18,4),(22,10),(7,17)),
            "summons":((5,5),(15,3),(21,13),(11,20)),
            "rx":((5,7),(16,4),(20,12),(8,19)),
            "galley":((3,6),(15,3),(22,13),(11,20),(6,17)),
            "tally":((6,7),(15,4),(20,14),(10,19)),
            "transcript":((5,7),(19,7),(20,17),(6,20)),
        }
        face={"letter":"#cba779","ticket":"#d8c68d","receipt":"#d3c7ac",
              "card":"#dac18e","wire":"#dbaf78","rail":"#b891a2",
              "map":"#aab49c","pass":"#9cb6aa","draft":"#a6b7bb",
              "rx":"#d7ded5","transcript":"#c0b19f"}.get(name,cream)
        d.polygon(shapes[name],fill=face,outline=outline)
        marks={
            "letter":(((4,9),(11,13),(16,6)),((8,16),(10,12)),((20,11),(13,11))),
            "contract":(((7,7),(14,5)),((8,9),(15,7)),((11,15),(13,12),(14,14),(16,12))),
            "ticket":(((8,11),(14,8)),((10,13),(15,11)),((16,8),(18,12),(16,16))),
            "manifest":(((6,8),(16,6)),((8,11),(18,8)),((10,13),(20,11)),((8,10),(12,17))),
            "timetable":(((7,8),(15,6)),((8,11),(17,8)),((9,14),(18,11)),((11,17),(18,14)),
                         ((8,8),(13,17)),((11,7),(16,15))),
            "page":(((7,8),(15,6)),((8,10),(15,8)),((9,12),(16,10))),
            "receipt":(((9,7),(12,6)),((10,10),(14,9)),((11,12),(15,11)),((12,15),(16,14))),
            "card":(((8,10),(14,8)),((10,12),(16,10))),
            "wire":(((7,8),(12,6)),((9,11),(16,8)),((10,13),(18,10)),((11,15),(17,13))),
            "rail":(((8,11),(14,8)),((10,14),(17,10)),((16,8),(18,12))),
            "map":(((5,15),(9,10),(13,14),(16,10),(20,11)),((10,8),(12,10),(16,7))),
            "pass":(((8,12),(10,14),(15,13),(18,10),(8,12)),((10,10),(10,8),(15,8),(16,11))),
            "draft":(((8,9),(17,6)),((9,12),(16,10),(18,8)),((16,12),(20,10))),
            "summons":(((8,6),(14,5)),((9,9),(16,7)),((11,12),(17,10))),
            "rx":(((8,10),(11,10),(11,6)),((9,12),(14,12)),((13,8),(16,10))),
            "galley":(((6,7),(15,5)),((7,9),(16,7)),((8,11),(11,10)),((9,13),(12,12)),
                      ((13,10),(17,9)),((14,12),(19,11)),((15,14),(19,13))),
            "tally":(((9,9),(12,14)),((11,8),(14,13)),((13,8),(16,12)),((9,13),(16,9))),
            "transcript":(((8,9),(16,9)),((8,12),(17,11)),((8,15),(15,14)),((9,17),(13,16))),
        }
        for line in marks[name]:
            d.line(line,fill=ink)
        if name in {"contract","summons"}:
            d.ellipse((15,13,18,16),fill="#a84545",outline=outline)
        elif name in {"wire","letter"}:
            d.point((15,8),fill="#e7c278")
    return image
