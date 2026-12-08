"""Build the detective's office from geometry sharing the walking projection."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from random import Random
from typing import Callable

from PIL import Image, ImageDraw

from rooms import ROOMS, ROOM_SPECS, dimensions, door_option, door_style, exit_span
from typography import font
from wide import WIDTH, HEIGHT, FLOOR_HEIGHT

IMAGE = Path(__file__).with_name("office-art.png")  # HUD lettering and portrait strip only.
SPAWN = (2, 7)
PISTOL_TILE = (4, 9)
BUILT_ROOMS = (0, 1, 2)

# Bounds are in floor coordinates, including furniture that overhangs its base.
BOOKCASE = (6.15, .15, 7.9, 1.15)
CABINET = (1.35, 1., 2.45, 2.35)
DESKTOP = (2.45, 1.85, 6.8, 3.48)
SOFA_BASE = (.25, 3.65, 1.95, 5.3)
SOFA_ARMS = ((.12, 3.8, .55, 5.2), (1.65, 3.8, 2.08, 5.2))
TABLE_CENTRE = (1.76, 8.)
TABLE_RADII = (.85, .48)
LAMP_CENTRE = (7.5, 6.)
STEP_DIRECTIONS = ((1, 0), (-1, 0), (0, 1), (0, -1))
WALK_STEPS = (*STEP_DIRECTIONS, (1, 1), (-1, -1), (1, -1), (-1, 1))
PLAYER_CLEARANCE = .32


_VIEW = ContextVar("room_projection",default=(1.,152,101,9.5,9.5))
FLOOR_START=-1.5
TEXTURE_END=12.
ROOM_BACKDROP = "#181824"
HOUSE_BRICK_TONES = (
    ("#242636", "#272939", "#2a2b3b", "#232534"),
    ("#302a37", "#2d2734", "#322b38", "#2b2633"),
)
HOUSE_MORTAR = "#1c1c2b"


def tile_pitch(room):
    return 1.0 if room==0 else 1.25


def floor_bounds(room):
    cols,rows=dimensions(room)
    pitch=tile_pitch(room)
    return FLOOR_START,FLOOR_START,-.5+(cols-1)*pitch,-.5+(rows-1)*pitch


def _view(room):
    _,_,right,bottom=floor_bounds(room)
    # A fixed camera scale per room type leaves sprite margins at 11×11.
    # Resizing changes only the crop and the camera's centre.
    scale=1. if room==0 else 284/(260*1.25)
    cx,cy=(right-1.5)/2,(bottom-1.5)/2
    ox=160-round(scale*(13*(cx-cy)))
    oy=(145 if room==0 else 141)-round(scale*(5.5*(cx+cy)))
    return scale,ox,oy,right,bottom


@contextmanager
def projecting(room):
    token=_VIEW.set(_view(room))
    try:
        yield
    finally:
        _VIEW.reset(token)


def _project(x,y,z,view):
    scale,ox,oy,_,_=view
    return ox+round(scale*(13*(x-y))),oy+round(scale*(5.5*(x+y)-z))


def point(x,y,z=0):
    return _project(x,y,z,_VIEW.get())


def room_point(room,x,y,z=0):
    return _project(x,y,z,_view(room))


def screen_to_world(room,x,y):
    scale,ox,oy,_,_=_view(room)
    dx,dy=(x-ox)/scale,(y-oy)/scale
    return (dy/5.5+dx/13)/2,(dy/5.5-dx/13)/2


def _axis_position(room,tile,axis=0):
    return -1+tile*tile_pitch(room)


def world_tile(room,x,y):
    pitch=tile_pitch(room)
    return tuple(max(0,min(count-1,round((coord+1)/pitch)))
                 for coord,count in zip((x,y),dimensions(room)))


def spawn_tile():
    return world_tile(0,SPAWN[0]-1,SPAWN[1]-1)


def pistol_offset():
    _,_,right,bottom=floor_bounds(0)
    return min(0,right-3.7),min(0,bottom-8.7)


def pistol_tile():
    dx,dy=pistol_offset()
    return world_tile(0,PISTOL_TILE[0]-1+dx,PISTOL_TILE[1]-1+dy)


def tile_point(room,x,y):
    return room_point(room,_axis_position(room,x,0),_axis_position(room,y,1))


def _poly(draw, coords, fill, outline="#35272b", width=1):
    points = [point(*p) for p in coords]
    draw.polygon(points, fill=fill, outline=outline)
    if width > 1 and outline:
        draw.line(points + points[:1], fill=outline, width=width)
    return points


def _line3(draw, coords, fill, width=1):
    draw.line([point(*p) for p in coords], fill=fill, width=width)


def _box(draw, x0, y0, x1, y1, z0, z1, top, face_x, face_y,
         outline="#33272b", depth=None):
    """Draw a box with all horizontal edges projected onto the walking axes."""
    a, b, c, d = ((x0,y0), (x1,y0), (x1,y1), (x0,y1))
    za = [(x,y,z1) for x,y in (a,b,c,d)]
    ba = [(x,y,z0) for x,y in (a,b,c,d)]
    faces = ((za[1], za[2], ba[2], ba[1]), (za[3], za[2], ba[2], ba[3]), za)
    for face, colour in zip(faces, (face_x, face_y, top)):
        pixels = _poly(draw, face, colour, outline)
        if depth is not None:
            ImageDraw.Draw(depth).polygon(pixels, fill=point(x1,y1)[1])


@dataclass(frozen=True)
class FurniturePose:
    """Place the same furniture model at any quarter turn on the floor."""

    x: float = 0
    y: float = 0
    quarter_turns: int = 0

    def transform(self, x, y, z=0):
        turns = self.quarter_turns % 4
        rotated_x,rotated_y = ((x,y),(-y,x),(-x,-y),(y,-x))[turns]
        return self.x+rotated_x,self.y+rotated_y,z

    def bounds(self, footprint):
        x0,y0,x1,y1 = footprint
        a,b,_ = self.transform(x0,y0)
        c,d,_ = self.transform(x1,y1)
        return min(a,c),min(b,d),max(a,c),max(b,d)

    @property
    def front_visible(self):
        return self.quarter_turns % 4 in (0,3)

    def box(self, draw, depth, bounds, low, high, top, side, front):
        if self.quarter_turns % 2:
            side,front = front,side
        _box(draw,*self.bounds(bounds),low,high,top,side,front,depth=depth)

    def polygon(self, draw, points, fill, outline="#35272b"):
        return _poly(draw,[self.transform(*xyz) for xyz in points],fill,outline)

    def line(self, draw, points, fill, width=1):
        _line3(draw,[self.transform(*xyz) for xyz in points],fill,width)


@dataclass(frozen=True)
class Furniture:
    render: Callable
    footprints: tuple
    pose: FurniturePose = FurniturePose()
    collision: tuple | None = None

    @property
    def bounds(self):
        return tuple(self.pose.bounds(rect) for rect in self.footprints)

    @property
    def silhouette_bounds(self):
        left,top,right,bottom = zip(*self.bounds)
        return min(left),min(top),max(right),max(bottom)

    @property
    def collision_bounds(self):
        return self.bounds if self.collision is None else (self.pose.bounds(self.collision),)

    @property
    def collision_box(self):
        return self.silhouette_bounds if self.collision is None else self.pose.bounds(self.collision)

    def draw(self, draw, depth):
        self.render(draw,depth,self.pose)


def _tile_floor(draw, woods=None):
    lo,hi=FLOOR_START,TEXTURE_END
    _poly(draw, ((lo,lo,0),(hi,lo,0),(hi,hi,0),(lo,hi,0)),
          "#57372e", "#35272b")
    rng = Random(1934)
    if woods is None:
        woods = ("#704737", "#79503b", "#674032", "#80533c", "#603a31")
    # Board seams run along +X. Board ends stagger across the +Y rows.
    for row in range(round((hi-lo)*2)):
        y0 = lo + row * .5
        y1 = y0 + .5
        x = lo
        while x < hi:
            length = rng.uniform(.6, 1.4) if x == lo and row % 2 else rng.uniform(1.5, 2.5)
            end = min(hi, x + length)
            _poly(draw, ((x,y0,0),(end,y0,0),(end,y1,0),(x,y1,0)),
                  rng.choice(woods), "#452e2b")
            for grain in range(rng.randrange(1,3)):
                gx = rng.uniform(x+.15, max(x+.16,end-.2))
                gy = rng.uniform(y0+.1,y1-.1)
                _line3(draw, ((gx,gy,1),(min(end,gx+.35),gy+.025,1)),
                       rng.choice(("#9b6947", "#51332d", "#aa7449")))
            x = end


def _walls(draw,wall_colour="#26383a"):
    """Clip the final wall panel at the room edge without changing its size."""
    for axis,end in enumerate(_VIEW.get()[3:]):
        def wp(t,z):
            return (t,-1.5,z) if axis==0 else (-1.5,t,z)

        _poly(draw,(wp(-1.5,0),wp(end,0),wp(end,84),wp(-1.5,84)),wall_colour,None)
        t=-1.5
        i=0
        while t<end:
            stop=min(t+1,end)
            colour=("#51352f","#5d3b31","#674132","#49312e")[i%4]
            _poly(draw,(wp(t,0),wp(stop,0),wp(stop,33),wp(t,33)),colour,"#34282b")
            if stop>t+.13:
                inset=min(stop,t+.88)
                _poly(draw,(wp(t+.12,4),wp(inset,4),wp(inset,29),wp(t+.12,29)),
                      "#57372f","#916142")
            _line3(draw,(wp(t,0),wp(t,18)),"#815239")
            _line3(draw,(wp(t,38),wp(t,82)),"#354649")
            t+=1
            i+=1
        for z,colour,width in ((17,"#704735",1),(19,"#b47b4d",2),(34,"#a56f48",2),
                               (37,"#443336",1),(84,"#b47b4d",2)):
            _line3(draw,(wp(-1.5,z),wp(end,z)),colour,width)


def _house_walls(draw):
    """Draw night brickwork on the two rear wall planes, above the viewport."""
    scale,_,_,*edges=_VIEW.get()
    for axis,(end,bricks) in enumerate(zip(edges,HOUSE_BRICK_TONES)):
        def wall(t,z):
            return (t,FLOOR_START,z) if axis==0 else (FLOOR_START,t,z)

        course_height=7
        top=(point(*wall(end,0))[1]/scale)//course_height+2
        for row in range(int(top)):
            low=row*course_height
            high=low+course_height
            left=FLOOR_START
            seam=left+(.7 if row%2 else 1.4)
            column=0
            while left<end:
                right=min(seam,end)
                tone=bricks[(column*3+row*5+column*row)%len(bricks)]
                _poly(draw,(wall(left,low),wall(right,low),wall(right,high),wall(left,high)),
                      tone,None)
                _line3(draw,(wall(left,low),wall(right,low)),HOUSE_MORTAR)
                _line3(draw,(wall(left,low),wall(left,high)),HOUSE_MORTAR)
                left,seam=right,seam+1.4
                column+=1


def _wall_details(draw):
    """Period door, night window, and case board laid directly on wall planes."""
    span=exit_span(0,3)
    opening=_doorway(0,3) if span else None
    window_visible=_VIEW.get()[3]>=1.9 and (not opening or opening[0]-.26>=1.90)
    if window_visible:
        # The window occupies its own bay, clear of the adjacent door trim.
        def window(x, z):
            return (x-1.15, -1.5, z)

        _poly(draw, [window(x,z) for x,z in ((.55,35),(3.05,35),(3.05,72),(.55,72))],
              "#182b45", "#bd8957", 2)
        _poly(draw, [window(x,z) for x,z in ((.72,38),(2.88,38),(2.88,69),(.72,69))],
              "#172c50", "#50352f")
        for x,z,w,h,colour in ((.9,42,.12,3,"#f3bc69"),(1.25,54,.12,4,"#ffd47e"),
                               (1.75,44,.13,3,"#a7c9d2"),(2.12,59,.12,3,"#f3bc69"),
                               (2.5,48,.13,4,"#e7a65d")):
            _poly(draw, (window(x,z),window(x+w,z),window(x+w,z+h),window(x,z+h)),
                  colour, None)
        _line3(draw, (window(1.78,38),window(1.78,69)), "#aa7950", 2)
        _line3(draw, (window(.72,53),window(2.88,53)), "#aa7950", 2)

    span=exit_span(0,1)
    opening=_doorway(0,1) if span else None
    if _VIEW.get()[4]>=5.25 and (not opening or opening[1]+.26<=2.25 or opening[0]-.26>=5.25):
        # Cork case board mounted on the left wall. Its long edges follow the other floor axis.
        _poly(draw, ((-1.5,2.25,33),(-1.5,5.25,33),(-1.5,5.25,62),(-1.5,2.25,62)),
              "#804d39", "#c18b56", 2)
        _poly(draw, ((-1.5,2.4,35),(-1.5,5.1,35),(-1.5,5.1,60),(-1.5,2.4,60)),
              "#986342", "#56372e")
        for y,z in ((2.65,37),(3.55,43),(4.45,37),(2.8,52),(4.6,52)):
            _poly(draw, ((-1.5,y,z),(-1.5,y+.54,z),(-1.5,y+.54,z+5),(-1.5,y,z+5)),
                  "#e1c79d", "#76513b")
        _line3(draw, ((-1.5,2.7,39),(-1.5,4.75,54)), "#ae3c3e", 2)
        _line3(draw, ((-1.5,4.85,39),(-1.5,2.8,55)), "#ae3c3e", 2)
        for y,z in ((2.65,37),(3.55,43),(4.45,37),(2.8,52),(4.6,52)):
            px,py=point(-1.5,y+.27,z+2)
            draw.ellipse((px-1,py-1,px+1,py+1),fill="#a82e38")
    return window_visible


def _rug(draw):
    x0,x1,y0,y1 = 2.0,6.8,3.5,6.7
    _poly(draw, ((x0,y0,1),(x1,y0,1),(x1,y1,1),(x0,y1,1)),
          "#6b3044", "#d9aa65", 2)
    _poly(draw, ((x0+.18,y0+.18,2),(x1-.18,y0+.18,2),
                 (x1-.18,y1-.18,2),(x0+.18,y1-.18,2)),
          "#a06b4c", "#edcc82", 1)
    _poly(draw, ((x0+.34,y0+.34,2),(x1-.34,y0+.34,2),
                 (x1-.34,y1-.34,2),(x0+.34,y1-.34,2)),
          "#5d2b42", "#d9aa65", 1)
    # Repeated medallions are made in floor coordinates, not painted at screen angles.
    for x in (2.65,3.45,4.25,5.05,5.85,6.35):
        cx,cy=point(x,5.1,3)
        draw.polygon(((cx,cy-3),(cx+5,cy),(cx,cy+3),(cx-5,cy)),
                     fill="#d9aa65",outline="#422a36")
        draw.point((cx,cy),fill="#a43f4d")


def _bookcase(draw, depth, pose):
    pose.box(draw,depth,BOOKCASE,0,48,
         "#704733", "#492e2d", "#5b3830")
    if not pose.front_visible:
        return
    # Shelves and colored book spines lie in planes parallel to the floor axes.
    for z in (10,21,32,42):
        pose.line(draw, ((6.2,1.16,z),(7.88,1.16,z)), "#c08b53", 2)
    colors=("#7d333b","#2e5961","#ae7541","#334b67","#8b5837","#73506c")
    rng=Random(30)
    for shelf,zbase in enumerate((11,22,33,43)):
        x=6.28
        while x<7.78:
            w=rng.choice((.12,.16,.20))
            h=rng.uniform(5,8)
            pose.polygon(draw, ((x,1.13,zbase),(x+w,1.13,zbase),
                         (x+w,1.13,zbase+h),(x,1.13,zbase+h)),
                  colors[(round(x*11)+shelf)%len(colors)], "#352a30")
            x+=w+.035


def _filing_cabinet(draw, depth, pose):
    pose.box(draw,depth,CABINET,0,27,
         "#657078", "#41444c", "#51545b")
    if not pose.front_visible:
        return
    for z in (4,10,16,22):
        pose.polygon(draw, ((1.43,2.36,z),(2.35,2.36,z),(2.35,2.36,z+4.7),(1.43,2.36,z+4.7)),
              "#737b7c", "#34363d")
        pose.line(draw, ((1.82,2.37,z+2.4),(1.98,2.37,z+2.4)), "#d0ad70", 2)


def _desk(draw, depth, pose=FurniturePose()):
    # Two drawer pedestals support one top; every edge is a projected X/Y edge.
    for x0,x1 in ((2.8,3.75),(5.55,6.45)):
        pose.box(draw,depth,(x0,2.0,x1,3.35),0,14,"#795039","#59362e","#67402f")
        for z in (2,6,10):
            pose.polygon(draw, ((x0+.08,3.36,z),(x1-.08,3.36,z),
                         (x1-.08,3.36,z+3.1),(x0+.08,3.36,z+3.1)),
                  "#80543a", "#392c2c")
            pose.line(draw, ((x0+.38,3.37,z+1.5),(x0+.56,3.37,z+1.5)), "#e3b76f", 2)
    pose.box(draw,depth,DESKTOP,14,17,"#76513b","#53372f","#64402f")
    # Green blotter and gold stitched border on the angled desk top.
    pose.polygon(draw, ((3.05,2.05,18),(6.35,2.05,18),(6.35,3.22,18),(3.05,3.22,18)),
          "#355044", "#c19a58")
    pose.line(draw, ((3.2,2.2,19),(6.2,2.2,19)), "#6b8b68")
    pose.line(draw, ((3.2,3.05,19),(6.2,3.05,19)), "#6b8b68")
    # Typewriter case, platen, keys and paper are small boxes in the same plane.
    pose.box(draw,depth,(4.35,2.25,5.7,2.93),18,23,"#292c34","#20222a","#252831")
    pose.polygon(draw, ((4.55,2.34,24),(5.48,2.34,24),(5.48,2.43,24),(4.55,2.43,24)),
          "#e7d6ad", "#5a4640")
    for row in range(2):
        for col in range(5):
            x=4.55+col*.16
            y=2.56+row*.16
            pose.polygon(draw, ((x,y,24),(x+.09,y,24),(x+.09,y+.08,24),(x,y+.08,24)),
                  "#bdb5a1", "#333039")
    # Banker lamp: brass stem remains vertical while its base follows the floor.
    pose.box(draw,depth,(3.38,2.55,3.75,2.92),18,19,"#c99b4b","#77502f","#9b6b3b")
    pose.line(draw, ((3.56,2.72,19),(3.56,2.72,31)), "#d5a74f", 2)
    pose.polygon(draw, ((3.1,2.43,31),(4.02,2.43,31),(3.86,3.02,36),(3.27,3.02,36)),
          "#25644f", "#d8ad5e")
    pose.line(draw, ((3.25,3.00,36),(3.9,3.00,36)), "#f2d27c", 2)
    # A small rotary telephone and paper stack complete the PI's work surface.
    pose.box(draw,depth,(5.92,2.45,6.42,2.92),18,20,"#292831","#1e2028","#25232c")
    cx,cy=point(*pose.transform(6.17,2.68,21))
    draw.ellipse((cx-3,cy-3,cx+3,cy+3),fill="#c79b5c",outline="#312831")
    pose.polygon(draw, ((3.28,2.25,18),(3.88,2.25,18),(3.88,2.53,18),(3.28,2.53,18)),
          "#e5d1a6", "#8b6547")
    pose.line(draw, ((3.36,2.32,19),(3.78,2.32,19)), "#765b4a")


def _sofa(draw, depth, pose):
    pose.box(draw,depth,SOFA_BASE,0,9,"#57313a","#3e2931","#4b2b35")
    seat = ((.4,3.8,1.8,5.15),9,15,"#9a3547","#682c39","#7b3040")
    back = ((.38,3.65,1.82,4.18),15,32,"#8d3041","#612a38","#722c3b")
    if pose.front_visible:
        pose.box(draw,depth,*back)
    pose.box(draw,depth,*seat)
    arms=sorted(SOFA_ARMS,key=lambda arm:sum(pose.transform(
        (arm[0]+arm[2])/2,(arm[1]+arm[3])/2)[:2]))
    for arm in arms:
        pose.box(draw,depth,arm,9,20,"#8e3041","#622a37","#752c3b")
    if not pose.front_visible:
        pose.box(draw,depth,(.12,3.65,2.08,4.18),9,32,"#853745","#582b36","#703340")
        for z in (11,29):
            pose.line(draw,((.19,3.65,z),(2.01,3.65,z)),"#a65759")
    else:
        for x in (.65,1.05,1.45):
            cx,cy=point(*pose.transform(x,4.19,26))
            draw.ellipse((cx-1,cy-1,cx+1,cy+1),fill="#d39773")
        pose.line(draw, ((.5,4.5,16),(1.7,4.5,16)), "#bc5a5b")


def _round_table(draw,depth,offset=(0,0)):
    cx,cy=(value+delta for value,delta in zip(TABLE_CENTRE,offset))
    rx,ry = TABLE_RADII
    # Isometric ellipse is sampled in world space, so its rim follows both axes.
    ring=[]
    for i in range(16):
        import math
        a=math.tau*i/16
        ring.append((cx+rx*math.cos(a),cy+ry*math.sin(a),10))
    _poly(draw, ring, "#714332", "#d0a05e", 2)
    for ox,oy in ((-.55,-.3),(.55,-.3),(-.55,.3),(.55,.3)):
        _line3(draw, ((cx+ox,cy+oy,9),(cx+ox,cy+oy,0)), "#6b432f", 2)
    if depth is not None:
        mask = ImageDraw.Draw(depth)
        mask.polygon([point(*p) for p in ring], fill=point(cx,cy+ry)[1])
        for ox,oy in ((-.55,-.3),(.55,-.3),(-.55,.3),(.55,.3)):
            mask.line((point(cx+ox,cy+oy,9),point(cx+ox,cy+oy)),
                      fill=point(cx,cy+ry)[1],width=2)


def _draw_pistol(draw,fill=None,offset=(0,0)):
    # Draw the same pixels in the furniture mask and in the room image.
    x,y=(value+delta for value,delta in zip(TABLE_CENTRE,offset))

    def stroke(points, colour, width):
        _line3(draw, [(x+dx,y+dy,z) for dx,dy,z in points], fill or colour, width)

    stroke(((-.38,0,12),(.34,0,12)), "#272932", 3)
    stroke(((.22,0,13),(.50,0,13)), "#aeb1ae", 2)
    stroke(((-.24,0,12),(-.34,.22,12),(-.20,.34,12)), "#754332", 3)
    stroke(((-.16,-.04,13),(-.16,.04,13)), "#d0b178", 1)


def _floor_lamp(draw, depth):
    x,y = LAMP_CENTRE
    cx,cy=point(x,y)
    draw.ellipse((cx-4,cy-2,cx+4,cy+2),fill="#b58546",outline="#49302a")
    _line3(draw, ((x,y,2),(x,y,39)), "#bd914e", 2)
    shade = _poly(draw, ((x-.55,y-.35,38),(x+.55,y-.35,38),
                 (x+.38,y+.38,48),(x-.38,y+.38,48)),
          "#c18b50", "#f0c875", 2)
    _line3(draw, ((x-.38,y+.38,48),(x+.38,y+.38,48)), "#f6d98a", 2)
    if depth is not None:
        mask = ImageDraw.Draw(depth)
        near = point(x,y)[1]
        mask.ellipse((cx-4,cy-2,cx+4,cy+2),fill=near)
        mask.line((point(x,y,2),point(x,y,39)),fill=near,width=2)
        mask.polygon(shade,fill=near)
        mask.line(shade[2:4],fill=near,width=2)


def _doorway(room,direction):
    span=exit_span(room,direction)
    axis=1 if direction<2 else 0
    spacing=tile_pitch(room)
    first=_axis_position(room,span.start,axis)-spacing/2
    last=_axis_position(room,span.stop-1,axis)+spacing/2
    return max(FLOOR_START,first),min(floor_bounds(room)[2+axis],last)


def _edge(direction,lateral,run,z=0):
    # Negative run lies inside the current room; positive run leads out.
    limit=_VIEW.get()[3 if direction<2 else 4]
    edge=limit+run if direction in (0,2) else FLOOR_START-run
    return (edge,lateral,z) if direction<2 else (lateral,edge,z)


def _deck_extension(draw,direction,first,last):
    # Continue the real pier's seams over the edge by only a few screen pixels.
    if direction<2:
        cuts=[first,*(-1.5+n*.5 for n in range(1,27) if first<-1.5+n*.5<last),last]
    else:
        cuts=[first,*([2.35] if first<2.35<last else []),last]
    base=("#6f6553","#695a4e","#775f4f","#887262")
    for a,b in zip(cuts,cuts[1:]):
        midpoint=(a+b)/2
        row=int((midpoint+1.5)*2) if direction<2 else int((_VIEW.get()[4]+1.499)*2) if direction==2 else 0
        side=int(direction==0) if direction<2 else int(midpoint>2.35)
        rgb=tuple(bytes.fromhex(base[(row+side)%4][1:]))
        for n,fade in enumerate((.93,.72,.48)):
            inside=.105*n
            outside=.105*(n+1)
            shade=tuple(round(value*fade+dark*(1-fade)) for value,dark in zip(rgb,(32,37,47)))
            _poly(draw,(_edge(direction,a,inside),_edge(direction,b,inside),
                        _edge(direction,b,outside),_edge(direction,a,outside)),shade,None)
        _line3(draw,(_edge(direction,a,0),_edge(direction,a,.315)),"#443d43")


def _exit_floor(draw,room,direction,style,first,last):
    if style=="Deck boards":
        _deck_extension(draw,direction,first,last)
        return
    target=ROOMS[room][1][direction]
    spec=ROOM_SPECS[target] or {}
    source=ROOM_SPECS[room] or {}
    floor=("Street paving" if style=="Cobblestones"
           else spec.get("floor",source.get("floor","Oak boards")))
    colours={
        "Street paving":("#706872","#514c59","#353440"),
        "Pier decking":("#8a715b","#635449","#423b3c"),
        "Oak boards":("#8e5f47","#674b40","#453741"),
        "Ceramic tile":("#92958d","#686f70","#434958"),
        "Concrete slabs":("#666975","#525560","#373946"),
        "Grass":("#607252","#465442","#333e3d"),
    }[floor]
    length=1.0 if style=="Cobblestones" else .88
    strips=3
    stone={"Small":.40,"Medium":.62,"Large":.90}[door_option(room,direction).get("stone_size","Medium")]
    units=max(1,round((last-first)/(.50 if floor=="Pier decking" else stone)))
    if floor=="Street paving":
        strips={"Small":4,"Medium":3,"Large":2}[door_option(room,direction).get("stone_size","Medium")]
    shades=[colours[round(i*2/(strips-1))] for i in range(strips)]
    for i in range(strips):
        near=-.18+i*(length+.18)/strips
        far=-.18+(i+1)*(length+.18)/strips
        for n in range(units):
            a=first+(last-first)*n/units
            b=first+(last-first)*(n+1)/units
            if floor=="Street paving" and i%2:
                offset=(b-a)*.46
                a,b=min(a+offset,last),min(b+offset,last)
                if n==0:
                    _poly(draw,(_edge(direction,first,near),_edge(direction,a,near),
                                _edge(direction,a,far),_edge(direction,first,far)),shades[i],"#3a3742")
            shade=shades[i]
            outline=("#433b45" if i==0 else "#393440") if floor!="Pier decking" else None
            _poly(draw,(_edge(direction,a,near),_edge(direction,b,near),
                        _edge(direction,b,far),_edge(direction,a,far)),shade,outline)
            if floor=="Pier decking":
                _line3(draw,(_edge(direction,a,near),_edge(direction,a,far)),"#463b3f")


def _door_leaf(draw,direction,first,last):
    # The hinge sits on the threshold and the leaf swings past the room edge.
    hinge=last-.12
    leaf=(last-first)*.80
    swing=min(.95,leaf*.46)

    def door(t,z):
        return _edge(direction,hinge-leaf*t,swing*t,z)

    for inset,lo,hi,col in ((0,0,48,"#76503a"),(.13,5,21,"#91694d"),(.13,26,43,"#a67b57")):
        _poly(draw,(door(inset,lo),door(1-inset,lo),door(1-inset,hi),door(inset,hi)),
              col,"#49343b")
    px,py=point(*door(.83,23))
    draw.ellipse((px-1,py-1,px+1,py+1),fill="#e4b86a")



def _draw_doorways(room,image,depth,foreground,freestanding=False,floors_only=False,
                   frame_only=False):
    draw=ImageDraw.Draw(image)
    posts=[]
    for direction,target in enumerate(ROOMS[room][1]):
        if target<0:
            continue
        front=direction in (0,2)
        if foreground!=front:
            continue
        style=door_style(room,direction)
        wide=len(exit_span(room,direction))>2
        first,last=_doorway(room,direction)
        if style!="Normal door" or wide:
            if style!="Normal door" and not front and not freestanding and not frame_only:
                _poly(draw,(_edge(direction,first,0),_edge(direction,last,0),
                            _edge(direction,last,47),_edge(direction,first,47)),
                      "#292532","#51404a")
            if not frame_only and (style!="Normal door" or front or freestanding):
                _exit_floor(draw,room,direction,style,first,last)
            if style!="Normal door":
                continue
        if floors_only:
            continue
        if not front:
            def wall(t,z):
                return _edge(direction,t,0,z)
            if not freestanding:
                # Paint the opening over the wall first, then extend its floor.
                _poly(draw,(wall(first-.26,0),wall(last+.26,0),
                            wall(last+.26,55),wall(first-.26,55)),"#805739","#c28a53",2)
                _poly(draw,(wall(first,0),wall(last,0),wall(last,49),wall(first,49)),
                      "#211e29","#46332d")
                if wide:
                    _exit_floor(draw,room,direction,style,first,last)
                for t in (first-.1,last+.1):
                    _line3(draw,(wall(t,0),wall(t,52)),"#b58a61",3)
                if not wide:
                    _door_leaf(draw,direction,first,last)
                _poly(draw,(wall(first-.26,49),wall(last+.26,49),
                            wall(last+.26,55),wall(first-.26,55)),"#805739","#c28a53")
                _line3(draw,(wall(first-.1,52),wall(last+.1,52)),"#c2986b",3)
                continue
        def box(start,stop):
            limit=_VIEW.get()[3 if direction<2 else 4]
            low,high=(limit-.31,limit) if front else (-1.5,-1.19)
            return (low,start,high,stop) if direction<2 else (start,low,stop,high)
        jambs=(box(first-.30,first),box(last,last+.30))
        lintel=box(first-.30,last+.30)
        posts.extend(jambs)

        def frame_piece(bounds,low,high):
            def paint(draw,mask):
                _box(draw,*bounds,low,high,"#c19c6f","#71503c","#a7784e",depth=mask)
            _draw_furniture(image,depth,paint,bounds)

        for jamb in jambs:
            frame_piece(jamb,0,52)
        if not front and not wide:
            _door_leaf(draw,direction,first,last)
        frame_piece(lintel,49,55)
    return posts


def _front_edge_depth(size, footprint):
    """Project the nearest edge of the footprint into each screen column."""
    x0,y0,x1,y1 = footprint
    left_x,left_y = point(x0,y1)
    corner_x,corner_y = point(x1,y1)
    right_x,right_y = point(x1,y0)

    def interpolate(x, start_x, start_y, end_x, end_y):
        if end_x==start_x:
            return max(start_y,end_y)
        offset = max(0,min(x-start_x,end_x-start_x))
        return round(start_y + offset*(end_y-start_y)/(end_x-start_x))

    values = bytes(
        interpolate(x,left_x,left_y,corner_x,corner_y) if x <= corner_x
        else interpolate(x,corner_x,corner_y,right_x,right_y)
        for x in range(size[0])
    )
    return Image.frombytes("L",size,values*size[1])


def _draw_furniture(image, depth, render, footprint):
    layer = Image.new("RGBA", image.size)
    render(ImageDraw.Draw(layer), None)
    # The local front edge determines depth, and the alpha limits it to
    # actual furniture pixels, including decorations and gaps between legs.
    depth.paste(_front_edge_depth(image.size,footprint), (0,0), layer.getchannel("A"))
    image.alpha_composite(layer)


def _switchboard(draw, depth, pose):
    pose.box(draw,depth,SWITCHBOARD,0,16,"#815842","#45302d","#604139")
    pose.box(draw,depth,(0,0,2.8,.45),16,39,"#765543","#483433","#382d31")
    if pose.front_visible:
        for row in range(3):
            for col in range(9):
                x,z = .27+col*.27,24+row*4
                pose.line(draw,((x,.46,z),(x+.04,.46,z)), "#c8ab7b",2)
        for x,colour in ((.64,"#a84f48"),(1.46,"#bc9b62"),(2.19,"#456e68")):
            pose.line(draw,((x,.47,27),(x+.14,.57,21),(x+.39,.94,17)),colour,2)
        pose.line(draw,((.24,1.2,9),(2.56,1.2,9)),"#916446")


def _records_table(draw, depth, pose):
    pose.box(draw,depth,(0,0,.4,1.3),0,15,"#775844","#53392f","#69503d")
    pose.box(draw,depth,(2.1,0,2.5,1.3),0,15,"#775844","#53392f","#69503d")
    pose.box(draw,depth,RECORDS_TABLE,15,18,"#95724e","#563f31","#674833")
    for x,colour in ((.28,"#bf9c6b"),(.99,"#b18657"),(1.65,"#c2a579")):
        pose.box(draw,depth,(x,.2,x+.53,.85),18,20,colour,"#785942","#8d684b")
        pose.line(draw,((x+.08,.49,21),(x+.44,.49,21)),"#725546")


SWITCHBOARD = (0,0,2.8,1.2)
RECORDS_TABLE = (0,0,2.5,1.3)

ROOM_FURNITURE = {
    0: (
        Furniture(_bookcase,(BOOKCASE,),FurniturePose(0,-1.6)),
        Furniture(_filing_cabinet,(CABINET,),FurniturePose(-.7,-2.45)),
        Furniture(_sofa,(SOFA_BASE,*SOFA_ARMS),FurniturePose(-5.1,4,3)),
    ),
    1: (
        Furniture(_bookcase,(BOOKCASE,),FurniturePose(-6.8,-1.6)),
        Furniture(_bookcase,(BOOKCASE,),FurniturePose(-4.6,-1.6)),
        Furniture(_bookcase,(BOOKCASE,),FurniturePose(-2.4,-1.6)),
        Furniture(_filing_cabinet,(CABINET,),FurniturePose(-2.45,4.6,3)),
        Furniture(_filing_cabinet,(CABINET,),FurniturePose(-2.45,6.2,3)),
        Furniture(_records_table,(RECORDS_TABLE,),FurniturePose(5.4,1.5)),
    ),
    2: (
        Furniture(_switchboard,(SWITCHBOARD,),FurniturePose(6.35,-1.45)),
        Furniture(_switchboard,(SWITCHBOARD,),FurniturePose(-1.45,9.0,3)),
        Furniture(_filing_cabinet,(CABINET,),FurniturePose(-2.45,2,3)),
        Furniture(_records_table,(RECORDS_TABLE,),FurniturePose(5.6,6.15)),
    ),
}


@lru_cache(maxsize=len(BUILT_ROOMS))
def assembled_room(room):
    image=Image.new("RGBA",(WIDTH,FLOOR_HEIGHT),"#181824")
    draw=ImageDraw.Draw(image)
    depth=Image.new("L",(WIDTH,HEIGHT))
    _tile_floor(draw)
    _walls(draw,("#26383a","#373b42","#293e48")[room])
    if room == 0:
        _wall_details(draw)
        _rug(draw)

    _draw_doorways(room,image,depth,foreground=False)
    objects = [(item.draw,item.silhouette_bounds) for item in ROOM_FURNITURE[room]]
    footprints = [rect for item in ROOM_FURNITURE[room] for rect in item.bounds]
    if room == 0:
        table_x,table_y = TABLE_CENTRE
        rx,ry = TABLE_RADII
        lamp_x,lamp_y = LAMP_CENTRE
        table = (table_x-rx,table_y-ry,table_x+rx,table_y+ry)
        lamp = (lamp_x-.28,lamp_y-.28,lamp_x+.28,lamp_y+.28)
        objects.extend(((_desk,DESKTOP),(_floor_lamp,lamp),(_round_table,table)))
        footprints.extend((DESKTOP,table,lamp))

    # Draw the open-edge door frames last so their posts remain visible.
    for render,bounds in sorted(objects,key=lambda item: point(*item[1][2:])[1]):
        _draw_furniture(image,depth,render,bounds)
    footprints.extend(_draw_doorways(room,image,depth,foreground=True))

    pickup = None
    if room == 0:
        pistol_x,pistol_y = point(*TABLE_CENTRE,12)
        left,top = pistol_x-10,pistol_y-5
        pickup = (left,top,image.convert("RGB").crop((left,top,left+20,top+13)))
        _draw_pistol(draw)
        _draw_pistol(ImageDraw.Draw(depth),point(table_x,table_y+ry)[1])
    return image.convert("RGB"),depth,pickup,tuple(footprints)


def room_barriers(room, footprints):
    # Test the whole cardinal step against the furniture and door jambs.
    barriers = {}
    cols,rows = dimensions(room)
    for tile_y in range(rows):
        for tile_x in range(cols):
            x,y = (_axis_position(room,tile_x,0),_axis_position(room,tile_y,1))
            for direction,(dx,dy) in enumerate(STEP_DIRECTIONS):
                source_x,source_y = tile_x-dx,tile_y-dy
                if not (0 <= source_x < cols and 0 <= source_y < rows):
                    continue
                from_x,from_y = (_axis_position(room,source_x,0),_axis_position(room,source_y,1))
                if any(
                    min(x,from_x)-PLAYER_CLEARANCE <= right
                    and max(x,from_x)+PLAYER_CLEARANCE >= left
                    and min(y,from_y)-PLAYER_CLEARANCE <= bottom
                    and max(y,from_y)+PLAYER_CLEARANCE >= top
                    for left,top,right,bottom in footprints
                ):
                    tile = (tile_x,tile_y)
                    barriers[tile] = barriers.get(tile,0) | (1 << direction)
    return barriers


def office_geometry(room):
    _,depth,_,footprints = assembled_room(room)
    return room_barriers(room,footprints),depth


@lru_cache
def reference():
    return Image.open(IMAGE).convert("RGB")


def draw_hud(image,title,links,objective,investigation=False):
    _,height=reference().size
    hud=reference().crop((0,round(height*.844),reference().width,height))
    image.paste(hud.resize((WIDTH,HEIGHT-FLOOR_HEIGHT),Image.Resampling.LANCZOS),(0,FLOOR_HEIGHT))
    details=Image.new("RGB",(191,41),"#080711")
    info=ImageDraw.Draw(details)
    small=font(11)
    detail=font(10)
    header=title.upper()
    while info.textlength(header,font=small)>183:
        header=header[:-2].rstrip()+"…"
    info.text((4,-1),header,font=small,fill="#ffe189")
    for y,pair in ((9,links[:2]),(19,links[2:])):
        text="  /  ".join(pair)
        while info.textlength(text,font=detail)>183:
            text=text[:-2].rstrip()+"…"
        info.text((4,y),text,font=detail,fill="#a7daf5")
    info.text((4,30),objective,font=detail,fill="#fff2d5")
    if investigation:
        info.rectangle((0,20,190,41),fill="#080711")
        info.text((4,20),"S Save   L Load   T Talk   E Use",font=detail,fill="#fff2d5")
        info.text((4,30),"C Clues   M Map   Space Act",font=detail,fill="#fff2d5")
    image.paste(details,(35,211))
    draw=ImageDraw.Draw(image)
    draw.rectangle((229,211,316,251),fill="#080711")
    draw.line((226,211,226,251),fill="#998bd8")
    draw.text((239,210),"CASE FILE [C]",font=small,fill="#fff089")
    draw.text((239,219),"HP",font=detail,fill="#a7daf5")
    if not investigation:
        draw.text((239,239),"PISTOL",font=small,fill="#a7daf5")
    draw.rectangle((284,243,296,248),fill="#5b526b")


def office_images():
    room,_,pickup_patch,_=assembled_room(0)
    image=Image.new("RGB",(WIDTH,HEIGHT))
    image.paste(room,(0,0))
    draw_hud(image,"Detective office  -  10:47 PM",
             ["R Switchboard","U Records room"],"Take the pistol by the side table.")
    return image,pickup_patch


BRICK_DITHER = (
    (0, 8, 2, 10),
    (12, 4, 14, 6),
    (3, 11, 1, 9),
    (15, 7, 13, 5),
)


def _house_palette_patterns():
    # Keep the mortar continuous. Mix the face shades at pixel scale instead
    # of letting several entire bricks round to the same colour as the joints.
    night = ((0, 0, 1),) * 16
    patterns = {bytes.fromhex(value[1:]): night for value in (HOUSE_MORTAR, ROOM_BACKDROP)}
    for side, tones in enumerate(HOUSE_BRICK_TONES):
        for shade in tones:
            rgb = bytes.fromhex(shade[1:])
            red = round((rgb[0] * 7 / 255 - 1) * 16) if side else 0
            blue = round((rgb[2] * 7 / 255 - 1) * 16)
            patterns[rgb] = tuple(
                (1 + (level < red), 1, 1 + (level < blue))
                for row in BRICK_DITHER for level in row
            )
    return patterns


def office_palette(image,reserved,sprite_colours=None,*,house_exterior=False):
    """Keep sprite/status indices compatible and use the rest for the room."""
    reserved=set(reserved)|{0,246,250}
    flexible=[i for i in range(256) if i not in reserved]
    patterns = _house_palette_patterns() if house_exterior else {}
    wall_colours = sorted({rgb for pattern in patterns.values() for rgb in pattern})
    wall_indices = dict(zip(wall_colours, flexible))
    flexible = flexible[len(wall_colours):]
    quantized=image.quantize(colors=len(flexible),dither=Image.Dither.NONE)
    source=quantized.getpalette()
    table=[(0,0,0)]*256
    for code in reserved:
        table[code]=(code>>5,code>>2&7,(0,2,5,7)[code&3])
    for index,code in enumerate(flexible):
        rgb=tuple((v*7+127)//255 for v in source[index*3:index*3+3])
        if (rgb[0]<<5|rgb[1]<<2|rgb[2]>>1)==0xe3:
            rgb=(rgb[0],rgb[1],5)
        table[code]=rgb
    for rgb, code in wall_indices.items():
        table[code] = rgb
    for index,colour in (sprite_colours or {}).items():
        table[index]=colour
    lookup=bytes(flexible).ljust(256,b"\0")
    indices = quantized.tobytes().translate(lookup)
    if patterns:
        indices = bytearray(indices)
        pattern_indices = {
            rgb: tuple(wall_indices[shade] for shade in pattern)
            for rgb, pattern in patterns.items()
        }
        pixels = image.tobytes()
        for offset in range(len(indices)):
            pattern = pattern_indices.get(pixels[3 * offset:3 * offset + 3])
            if pattern is not None:
                y, x = divmod(offset, image.width)
                indices[offset] = pattern[(y % 4) * 4 + x % 4]
        indices = bytes(indices)
    return table,indices


def nearest_indices(image,table):
    rgb=[tuple((v*255+3)//7 for v in item) for item in table]
    source=image.tobytes()
    return bytes(min(range(256),key=lambda i:sum((x-y)**2 for x,y in zip(pixel,rgb[i])))
                 for pixel in zip(source[::3],source[1::3],source[2::3]))
