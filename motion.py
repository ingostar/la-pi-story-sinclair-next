"""Build indexed walking and combat poses from the game's sprite artwork."""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from cast import FIGURES, figures
from detective import SPRITE_SIZE

WIDTH, HEIGHT = SPRITE_SIZE
FELONS = frozenset(("Voss","henchman"))


def aligned(sprite):
    canvas = Image.new("RGBA",SPRITE_SIZE)
    canvas.alpha_composite(sprite,((WIDTH-sprite.width)//2,HEIGHT-2-sprite.height))
    return canvas


def stride(sprite, phase, skirt):
    # Alternate the two leg regions below the coat or dress while holding the
    # head and torso on model. The nearer foot plants as the other lifts.
    if phase == 0:
        return sprite.copy()
    result = Image.new("RGBA",sprite.size)
    knee = 41 if skirt else 34
    split = WIDTH//2
    result.alpha_composite(sprite.crop((0,0,WIDTH,knee)),(0,-1))
    for side in (0,1):
        x0,x1 = (0,split) if side==0 else (split,WIDTH)
        section = sprite.crop((x0,knee,x1,HEIGHT))
        pixels = Image.new("RGBA",section.size)
        for y in range(section.height):
            offset = round((y+1)*(2 if skirt else 4)/section.height)
            sign = -1 if (side+phase)%2 else 1
            pixels.paste(section.crop((0,y,section.width,y+1)),(offset*sign,y))
        result.alpha_composite(pixels,(x0,knee-(side+phase)%2))
    return result


def strike(sprite, coat, shoot=False, left=False):
    if left:
        return ImageOps.mirror(strike(ImageOps.mirror(sprite),coat,shoot))
    result = sprite.copy()
    draw = ImageDraw.Draw(result)
    shoulder = (20,19)
    elbow = (25,16 if shoot else 18)
    wrist = (28 if shoot else 29,14 if shoot else 16)
    draw.line((shoulder,elbow,wrist),fill="#26222d",width=6)
    draw.line((shoulder,elbow,wrist),fill=coat,width=4)
    draw.line(((20,18),(25,15),(27,14 if shoot else 16)),fill="#958074",width=1)
    draw.rectangle((wrist[0]-1,wrist[1]-1,wrist[0]+2,wrist[1]+1),
                   fill="#ca9672",outline="#553d39")
    if shoot:
        draw.line(((28,13),(32,13)),fill="#9ba3a8",width=2)
        draw.point((33,12),fill="#ffdf85")
        draw.point((33,14),fill="#ee995e")
    return result


def detective_recoil(sprite, left):
    # Shift the shooting silhouette back one pixel and add a muzzle flash.
    if left:
        return ImageOps.mirror(detective_recoil(ImageOps.mirror(sprite),False))
    result = Image.new("RGBA",sprite.size)
    result.alpha_composite(sprite,(-2,0))
    alpha = result.getchannel("A")
    gun = [(x,y) for x in range(24,WIDTH) for y in range(8,29) if alpha.getpixel((x,y))]
    if gun:
        x = max(x for x,_ in gun)
        y = round(sum(yy for xx,yy in gun if xx==x)/sum(xx==x for xx,_ in gun))
        draw = ImageDraw.Draw(result)
        for dx,dy,colour in ((1,0,"#fff0aa"),(2,-1,"#ffb777"),(3,1,"#e69069"),
                             (2,2,"#fbce83")):
            draw.point((x+dx,y+dy),fill=colour)
    return result


@lru_cache(maxsize=16)
def turn_sheet(filename, rows):
    sheet=Image.open(Path(__file__).with_name(filename)).convert("RGBA")
    poses=[]
    for y in range(rows):
        row=[]
        for x in range(4):
            cell=sheet.crop((sheet.width*x//4,sheet.height*y//rows,
                             sheet.width*(x+1)//4,sheet.height*(y+1)//rows))
            bounds=cell.getchannel("A").point(lambda a:255 if a>=112 else 0).getbbox()
            crop=cell.crop(bounds)
            row.append(aligned(crop.resize((min(WIDTH,round(crop.width*49/crop.height)),49),
                                           Image.Resampling.LANCZOS)))
        poses.append(tuple(row))
    return tuple(poses)


def straight_aim(sprite, rear, flash=False):
    pose=sprite.copy()
    draw=ImageDraw.Draw(pose)
    x,y=(24,11) if rear else (12,13)
    draw.rectangle((x-1,y-1,x+1,y+2),fill="#342831")
    draw.line((x,y-1,x+1,y),fill="#b3a6a1")
    if flash:
        draw.point((x,y-2),fill="#fff0aa")
        draw.point((x+2,y-3),fill="#ffb777")
        draw.point((x-1,y-3),fill="#e69069")
    return pose


def shoulder_center(pose):
    """Use the shoulders for horizontal registration and leave the soles aligned."""
    left,_,right,_=pose.getchannel("A").crop((0,12,WIDTH,22)).getbbox()
    return (left+right)/2


def passing_pose(standing, phase, sideways):
    """Lift the passing shoe and let the whole coat follow the weight shift."""
    left,_,right,_=standing.getchannel("A").crop((0,25,WIDTH,31)).getbbox()
    hips=(left+right)//2
    xs=(0,hips-4,hips+4,WIDTH)
    ys=(0,24,32,40,46,HEIGHT)

    def source(x,y):
        lower=max(0,y-24)
        if not lower or x in (0,WIDTH):
            return x,y
        weight=max(0,min(1,((x-hips)*phase+4)/8))
        hem=min(1,lower/13)
        lift=max(0,(y-34)/18)*weight
        sway=(1.4 if sideways else .9)*phase*hem
        # The two coat panels respond differently to the lifted knee.
        return (x-sway*(1-.45*weight)+sideways*2.2*lift,
                y+weight*hem+2*lift)

    mesh=[]
    for x0,x1 in zip(xs,xs[1:]):
        for y0,y1 in zip(ys,ys[1:]):
            quad=tuple(value for point in ((x0,y0),(x0,y1),(x1,y1),(x1,y0))
                       for value in source(*point))
            mesh.append(((x0,y0,x1,y1),quad))
    return standing.transform(standing.size,Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)


def detective_walk(standing, first, second, sideways=0):
    """Use the complete hand-painted contact poses, including their coat folds."""
    shoulders=shoulder_center(standing)

    def contact(pose):
        shift=round(shoulders-shoulder_center(pose))
        aligned=Image.new("RGBA",standing.size)
        aligned.alpha_composite(pose,(shift,0))
        return aligned

    return (standing,contact(first),passing_pose(standing,1,sideways),
            contact(second),passing_pose(standing,-1,sideways))


def player_frames(original):
    front,back=turn_sheet("detective-turns.png",2)
    profile,actions=turn_sheet("action-turns.png",2)
    frames=[]
    for direction,old in enumerate(original):
        left=direction in (1,2)
        punch=actions[0 if direction in (0,2) else 1]
        if left:
            punch=ImageOps.mirror(punch)
        walk=detective_walk(*old[:3],-1 if left else 1)
        frames.append((*walk,old[6],detective_recoil(old[6],left),punch))
    for direction,turn in enumerate((front,back,profile,tuple(map(ImageOps.mirror,profile))),4):
        left=direction==7
        if direction>=6:
            aim=strike(turn[0],"#866048",shoot=True,left=left)
            recoil=detective_recoil(aim,left)
        else:
            aim=straight_aim(turn[3],direction==5)
            recoil=straight_aim(turn[3],direction==5,flash=True)
        sideways=(1 if direction==6 else -1) if direction>=6 else 0
        frames.append((*detective_walk(*turn[:3],sideways),aim,recoil,turn[3]))
    return tuple(frames)


@lru_cache(maxsize=1)
def cast_frames():
    sheet=figures()
    turns=turn_sheet("cast-turns.png",4)
    actions=turn_sheet("action-turns.png",2)[1]
    frames=[]
    for i,name in enumerate(FIGURES):
        base=aligned(sheet[name])
        front,back=turns[2*(i//4)][i%4],turns[2*(i//4)+1][i%4]
        poses=[]
        for direction,standing in enumerate((base,ImageOps.mirror(base),front,back)):
            poses.extend(stride(standing,n,name in {"Nora","operator","clerk","singer"}) for n in range(3))
            if name in FELONS:
                punch=actions[2 if name=="Voss" else 3]
                if direction==1:
                    punch=ImageOps.mirror(punch)
                colour="#514a50" if name=="Voss" else "#85604f"
                poses.extend((punch,strike(standing,colour,shoot=True,left=direction==1)))
            else:
                poses.extend((standing,standing))
        frames.append(tuple(poses))
    return tuple(frames)


def defeat_frames():
    """Four frames of recoil, knees giving way, and settling on the floor."""
    appearances=figures()
    poses=[]
    for name in ("Voss","henchman"):
        standing=ImageOps.mirror(appearances[name])
        stages=[]
        for angle, compression, shifted, dropped in (
            (12, 1.00, 1, 0),
            (32, .88, 4, 1),
            (61, .92, 7, 1),
            (84, 1.00, 9, 0),
        ):
            # Compress and bend the lower body during the stagger before
            # turning the whole silhouette toward the floor.
            legs=standing.height//3
            upper=standing.crop((0,0,standing.width,standing.height-legs))
            lower=standing.crop((0,upper.height,standing.width,standing.height))
            lower=lower.resize((lower.width,round(legs*compression)),Image.Resampling.LANCZOS)
            crouch=Image.new("RGBA",(standing.width+4,upper.height+lower.height))
            crouch.alpha_composite(upper,(0,0))
            crouch.alpha_composite(lower,(round((1-compression)*18),upper.height))
            tilted=crouch.rotate(-angle,resample=Image.Resampling.BICUBIC,expand=True)
            tilted=tilted.crop(tilted.getchannel("A").getbbox())
            pose=Image.new("RGBA",(68,52))
            pose.alpha_composite(tilted,((pose.width-tilted.width)//2+shifted,
                                         pose.height-2-tilted.height+dropped))
            stages.append(pose)
        poses.extend((tuple(stages),tuple(map(ImageOps.mirror,stages))))
    return tuple(poses)
