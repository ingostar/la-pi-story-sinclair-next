"""Tk pixel editor for the artwork embedded in a room design."""
from math import ceil, floor
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageColor, ImageDraw, ImageTk

from design import HOUSE_WALL, ammo_icon, catalogue, door_art, model_sprite, pistol_art, place_model, room_shell, wall_object
from evidence import ICONS, graphic
from office import room_point, screen_to_world
from pixel_assets import OBJECT_ORIGIN, artwork, encode
import rooms


def model_canvas_point(x, y):
    px, py = room_point(0, x, y)
    ox, oy = room_point(0, 0, 0)
    return px-ox+OBJECT_ORIGIN[0], py-oy+OBJECT_ORIGIN[1]


def draw_isometric_grid(draw, box):
    left, top, right, bottom = box
    ox, oy = room_point(0, 0, 0)
    limits = (screen_to_world(0, ox+x-OBJECT_ORIGIN[0], oy+y-OBJECT_ORIGIN[1])
              for x in (left, right) for y in (top, bottom))
    xs, ys = zip(*limits)
    x0, x1 = floor(min(xs)), ceil(max(xs))
    y0, y1 = floor(min(ys)), ceil(max(ys))

    def line(start, end, colour):
        a, b = model_canvas_point(*start), model_canvas_point(*end)
        draw.line((a[0]-left, a[1]-top, b[0]-left, b[1]-top), fill=colour)

    for x in range(x0, x1+1):
        line((x, y0), (x, y1), '#394858')
    for y in range(y0, y1+1):
        line((x0, y), (x1, y), '#394858')
    line((0, y0), (0, y1), '#516d86')
    line((x0, 0), (x1, 0), '#516d86')


class CollisionDialog(simpledialog.Dialog):
    def __init__(self, parent, size, name=None, customized=False):
        self.model = name
        self.initial = tuple(round(value, 5) for value in size)
        self.customized = customized
        super().__init__(parent, "Collision size" if name else "New object")

    def body(self, parent):
        if self.model is None:
            self.name_field = self.field(parent, 0, "Object name", "", 25)
        else:
            ttk.Label(parent, text=self.model).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.width_field = self.field(parent, 1, "Width", f"{self.initial[0]:g}")
        self.depth_field = self.field(parent, 2, "Depth", f"{self.initial[1]:g}")
        ttk.Label(parent, text="Floor units. Most rooms have 1.25 units per tile.\n"
                               "The footprint rotates with the object.").grid(
                                   row=3, column=0, columnspan=2, sticky="w", pady=(7, 0))
        if self.model is not None:
            ttk.Label(parent, text="Applies to every placement of this object.").grid(
                row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))
        return self.name_field if self.model is None else self.width_field

    @staticmethod
    def field(parent, row, label, value, width=10):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=2)
        entry = ttk.Entry(parent, width=width)
        entry.insert(0, value)
        entry.grid(row=row, column=1, sticky="w", pady=2)
        return entry

    def buttonbox(self):
        box = ttk.Frame(self, padding=5)
        box.pack(fill="x")
        if self.customized:
            ttk.Button(box, text="Use default", command=self.use_default).pack(side="left", padx=4)
        ttk.Button(box, text="Cancel", command=self.cancel).pack(side="right", padx=4)
        ttk.Button(box, text="OK", command=self.ok).pack(side="right", padx=4)
        self.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)

    def use_default(self):
        self.result = self.model, None
        self.cancel()

    def validate(self):
        name = self.model
        if name is None:
            name = self.name_field.get().strip()
            if not name or name == HOUSE_WALL or name in catalogue() or "/" in name or len(name) > 40:
                messagebox.showerror("Object name", "Use a unique name of 1–40 characters without a slash.",
                                     parent=self)
                return False
        try:
            size = tuple(float(field.get().replace(",", ".")) for field in (self.width_field, self.depth_field))
            rooms.collision_size(size)
        except ValueError:
            messagebox.showerror("Collision size", "Enter a width and depth greater than 0 and at most "
                                 f"{rooms.MAX_COLLISION_SIZE:g} floor units.", parent=self)
            return False
        if self.model is not None and not self.customized and size == self.initial:
            size = None
        self.result = name, size
        return True


def tool_icons(ink):
    """Draw the toolbar pictograms at their native display size."""
    icons = {}

    def icon(name):
        image = Image.new('RGBA', (24, 24))
        icons[name] = image
        return ImageDraw.Draw(image)

    pencil = icon('Pencil')
    pencil.polygon(((4, 20), (6, 13), (16, 3), (21, 8), (11, 18)), outline=ink, width=2)
    pencil.line(((14, 6), (18, 10)), fill=ink, width=2)

    eraser = icon('Eraser')
    eraser.polygon(((3, 15), (13, 4), (21, 11), (13, 20), (8, 20)), outline=ink, width=2)
    eraser.line(((8, 10), (16, 17)), fill=ink, width=2)

    bucket = icon('Fill')
    bucket.polygon(((3, 10), (10, 3), (18, 11), (10, 19)), outline=ink, width=2)
    bucket.line(((4, 11), (17, 11)), fill=ink, width=2)
    bucket.ellipse((18, 13, 21, 17), fill=ink)

    dropper = icon('Eyedropper')
    dropper.line(((5, 18), (15, 8)), fill=ink, width=3)
    dropper.line(((11, 6), (17, 12)), fill=ink, width=2)
    dropper.ellipse((13, 3, 20, 10), fill=ink)
    dropper.point((3, 21), fill=ink)

    icon('Line').line(((4, 19), (19, 4)), fill=ink, width=2)
    icon('Rectangle').rectangle((3, 5, 20, 18), outline=ink, width=2)
    icon('Ellipse').ellipse((3, 5, 20, 18), outline=ink, width=2)
    selection = icon('Select')
    for start, end in ((3, 7), (10, 13), (16, 20)):
        for edge in (3, 20):
            selection.line(((start, edge), (end, edge)), fill=ink, width=2)
            selection.line(((edge, start), (edge, end)), fill=ink, width=2)
    return icons


class PixelEditor:
    tools=('Pencil','Eraser','Fill','Eyedropper','Line','Rectangle','Ellipse','Select')
    magnifications=(1,2,3,4,6,8,12,16)
    kinds=('Objects','Wall objects','Room surfaces','Door frames','HUD','Screen art',
           'Clues','Pickups','Menu font','Detective','Cast','Defeat')

    def __init__(self, editor):
        self.editor=editor
        self.window=tk.Toplevel(editor.root)
        self.window.title('Pixel artwork')
        self.window.geometry('940x690')
        self.group=tk.StringVar(value=self.kinds[0])
        self.asset=tk.StringVar()
        self.direction=tk.StringVar(value='0')
        self.frame=tk.StringVar(value='0')
        self.tool=tk.StringVar(value=self.tools[0])
        self.zoom=tk.IntVar(value=4)
        self.zoom_choice=tk.StringVar(value='400%')
        self.brush=tk.IntVar(value=1)
        self.grid=tk.BooleanVar(value=False)
        self.iso_grid = tk.BooleanVar(value=True)
        self.show_footprint = tk.BooleanVar(value=True)
        self.filled=tk.BooleanVar(value=False)
        self.colour='#efd494'
        self.image=None
        self.key=None
        self.undo=[]
        self.redo=[]
        self.dirty=False
        self.clipboard=None
        self.selection=None
        self.selection_origin=None
        self.start=None
        self.stroke=None

        top=ttk.Frame(self.window,padding=5)
        top.pack(fill='x')
        self.combo(top,self.group,self.kinds,15,self.list_assets)
        self.assets=self.combo(top,self.asset,(),22,self.load)
        ttk.Label(top,text='View').pack(side='left')
        self.views=self.combo(top,self.direction,(),6,self.select_view)
        ttk.Label(top,text='Pose').pack(side='left')
        self.frames=self.combo(top,self.frame,(),4,self.load)
        for label,command in (('Apply',self.apply),('New object',self.add_model),('Delete',self.delete_asset),('Place',self.place)):
            ttk.Button(top,text=label,command=command).pack(side='left',padx=2)
        toolbar = ttk.Frame(self.window, padding=(5, 4))
        toolbar.pack(fill='x')
        self.add_tool_buttons(toolbar)

        guides = ttk.Frame(self.window, padding=5)
        guides.pack(fill='x')
        self.collision_button = ttk.Button(guides, text='Collision size…', command=self.edit_collision)
        self.collision_button.pack(side='left', padx=(0, 6))
        show_collision = ttk.Checkbutton(guides, text='Show collision',
                                         variable=self.show_footprint, command=self.paint)
        show_collision.pack(side='left', padx=(0, 6))
        iso_grid = ttk.Checkbutton(guides, text='Isometric grid', variable=self.iso_grid, command=self.paint)
        iso_grid.pack(side='left', padx=(0, 6))
        ttk.Checkbutton(guides, text='Pixel grid', variable=self.grid, command=self.paint).pack(side='left')
        self.reference_controls = (iso_grid, show_collision)
        ttk.Label(guides,text='Zoom').pack(side='left',padx=(8,0))
        ttk.Button(guides,text='−',width=3,command=lambda:self.step_zoom(-1)).pack(side='left')
        self.combo(guides,self.zoom_choice,[f'{n*100}%' for n in self.magnifications],6,
                   self.choose_zoom)
        ttk.Button(guides,text='+',width=3,command=lambda:self.step_zoom(1)).pack(side='left')

        choices=ttk.Frame(self.window,padding=5)
        choices.pack(fill='x')
        self.swatch=tk.Button(choices,text='Choose colour…',bg=self.colour,command=self.choose_colour)
        self.swatch.pack(side='left',padx=3)
        for colour in ('#211c24','#79503b','#efd494','#ffffff','#a14445','#39a573','#4a90ba'):
            tk.Button(choices,bg=colour,width=2,command=lambda c=colour:self.set_colour(c)).pack(side='left')
        ttk.Checkbutton(choices,text='Fill shapes',variable=self.filled).pack(side='left',padx=4)
        ttk.Label(choices,text='Brush').pack(side='left')
        self.combo(choices,self.brush,(1,2,3,4,6,8),3)

        commands=ttk.Frame(self.window,padding=5)
        commands.pack(fill='x')
        for label,command in (('Undo',self.undo_edit),('Redo',self.redo_edit),('Cut',self.cut),('Copy',self.copy),('Paste',self.paste),
                              ('Clear',self.clear),('Flip H',lambda:self.transform(Image.Transpose.FLIP_LEFT_RIGHT)),
                              ('Flip V',lambda:self.transform(Image.Transpose.FLIP_TOP_BOTTOM)),
                              ('Rotate 90°',lambda:self.transform(Image.Transpose.ROTATE_90)),
                              ('Import PNG',self.import_image),('Export PNG',self.export_image)):
            ttk.Button(commands,text=label,command=command).pack(side='left',padx=1)

        area=ttk.Frame(self.window)
        area.pack(fill='both',expand=True)
        area.rowconfigure(0,weight=1)
        area.columnconfigure(0,weight=1)
        self.canvas=tk.Canvas(area,highlightthickness=0,background='#212531')
        self.canvas.grid(row=0,column=0,sticky='nsew')
        for axis,side in (('x',(1,0,'ew')),('y',(0,1,'ns'))):
            bar=ttk.Scrollbar(area,orient='horizontal' if axis=='x' else 'vertical',command=getattr(self.canvas,axis+'view'))
            row,column,sticky=side
            bar.grid(row=row,column=column,sticky=sticky)
            self.canvas.configure(**{axis+'scrollcommand':bar.set})
        self.canvas.bind('<Button-1>',self.begin)
        self.canvas.bind('<B1-Motion>',self.drag)
        self.canvas.bind('<ButtonRelease-1>',self.finish)
        self.canvas.bind('<Button-2>',lambda e:self.canvas.scan_mark(e.x,e.y))
        self.canvas.bind('<B2-Motion>',lambda e:self.canvas.scan_dragto(e.x,e.y,gain=1))
        self.canvas.bind('<Button-3>',self.sample)
        self.canvas.bind('<Control-MouseWheel>',self.wheel_zoom)
        self.canvas.bind('<Control-Button-4>',self.wheel_zoom)
        self.canvas.bind('<Control-Button-5>',self.wheel_zoom)
        self.window.bind('<Control-z>',lambda _:self.undo_edit())
        self.window.bind('<Control-y>',lambda _:self.redo_edit())
        self.window.bind('<Control-c>',lambda _:self.copy())
        self.window.bind('<Control-x>',lambda _:self.cut())
        self.window.bind('<Control-v>',lambda _:self.paste())
        self.window.bind('<Delete>',lambda _:self.clear())
        self.window.bind('<Escape>',lambda _:self.deselect())
        self.window.protocol('WM_DELETE_WINDOW',self.close)
        self.status=tk.StringVar()
        ttk.Label(self.window, textvariable=self.status, padding=5).pack(fill='x')
        self.screens=None
        self.actors={}
        self.list_assets()

    def add_tool_buttons(self, toolbar):
        style = ttk.Style(self.window)
        style.configure('Pixel.Toolbutton', padding=(6, 4))
        active_ink = '#213247'
        style.map('Pixel.Toolbutton', background=[('selected', '#b9d5fc')],
                  foreground=[('selected', active_ink)])
        idle = tool_icons(style.lookup('TButton', 'foreground') or active_ink)
        active = tool_icons(active_ink)
        self.tool_photos = {
            name: tuple(ImageTk.PhotoImage(source[name], master=self.window) for source in (idle, active))
            for name in self.tools
        }
        for name, (normal, selected) in self.tool_photos.items():
            ttk.Radiobutton(toolbar, text=name, image=(normal, 'selected', selected),
                            compound='left', style='Pixel.Toolbutton',
                            variable=self.tool, value=name,
                            command=self.tool_selected).pack(side='left', padx=2)

    def tool_selected(self):
        tool = self.tool.get()
        self.canvas.configure(cursor='crosshair' if tool == 'Select' else '')
        if tool == 'Select':
            self.status.set('Drag to select pixels. Drag inside to move them. Esc clears the selection.')
        elif tool == 'Eyedropper':
            self.status.set('Click a coloured pixel to sample it. Right-click also samples while you draw.')
        elif self.image is not None:
            self.status.set(f'{self.asset.get()} · {self.image.width} × {self.image.height} px')

    @staticmethod
    def combo(parent,var,values,width,command=None):
        widget=ttk.Combobox(parent,textvariable=var,values=values,width=width,state='readonly')
        widget.pack(side='left',padx=3)
        if command:
            widget.bind('<<ComboboxSelected>>',lambda _:command())
        return widget

    def list_assets(self):
        if self.dirty:
            self.apply()
        group=self.group.get()
        if group in self.kinds[:2]:
            names=[name for name in catalogue() if wall_object(name)==(group=='Wall objects')]
        elif group in ('Room surfaces','Door frames','HUD'):
            names=[f'{row["id"]} {row["name"]}' for row in rooms.ROOM_SPECS]
        elif group=='Screen art':
            from art import screen_catalogue
            names,images,_=screen_catalogue()
            self.screens=dict(zip(names,images))
        elif group=='Clues':
            names=ICONS
        elif group=='Pickups':
            names=('Pistol','Ammo box')
        elif group=='Menu font':
            names=('Text glyphs',)
        else:
            from art import actor_art
            from cast import FIGURES
            self.actors[group]=actor_art(group)
            names={"Detective":("SE","NW","SW","NE","South","North","East","West"),
                   "Defeat":("Voss, right","Voss, left","Henchman, right","Henchman, left"),
                   "Cast":FIGURES}[group]
        self.assets.configure(values=names)
        if self.asset.get() not in names:
            self.asset.set(names[0] if names else '')
        views=tuple(str(i) for i in range(4)) if group in self.kinds[:2] else ('0',)
        self.views.configure(values=views)
        if self.direction.get() not in views:
            self.direction.set(views[0])
        self.load()

    def select_view(self):
        self.load()

    def load(self):
        if self.dirty:
            self.apply()
        group,name=self.group.get(),self.asset.get()
        state = ['!disabled'] if name and group in self.kinds[:2] else ['disabled']
        for control in (self.collision_button, *self.reference_controls):
            control.state(state)
        if not name:
            self.key=self.image=None
            self.frames.configure(values=())
            self.canvas.delete('all')
            self.status.set('Use New object to add artwork to this category.')
            return
        view=int(self.direction.get())
        frames=('0',)
        if group in self.kinds[:2]:
            key=f'object/{name}/{view}'
            image=model_sprite(name,view)
        elif group in ('Room surfaces','Door frames','HUD'):
            index=next(i for i,room in enumerate(rooms.ROOM_SPECS) if int(name.split()[0])==room['id'])
            if group=='HUD':
                from art import room_hud
                key=f'hud/{rooms.ROOM_SPECS[index]["id"]}'
                image=room_hud(index)
            elif group=='Door frames':
                key=f'front doors/{rooms.ROOM_SPECS[index]["id"]}'
                image=door_art(index)
            else:
                key=f'room/{rooms.ROOM_SPECS[index]["id"]}'
                image=room_shell(index)
        elif group=='Screen art':
            key=f'screen/{name}'
            image=artwork(key,self.screens[name])
        elif group=='Clues':
            key=f'clue/{name}'
            image=graphic(name)
        elif group=='Pickups':
            key='pickup/pistol' if name=='Pistol' else 'pickup/ammo'
            image=pistol_art() if name=='Pistol' else ammo_icon()
        elif group=='Menu font':
            from guidance import glyph_atlas
            key='font/menu'
            image=glyph_atlas()
        else:
            index=list(self.assets['values']).index(name)
            poses=self.actors[group][index]
            frames=tuple(str(i) for i in range(len(poses)))
            if self.frame.get() not in frames:
                self.frame.set('0')
            frame=int(self.frame.get())
            key=f'actor/{group}/{index}/{frame}'
            image=artwork(key,poses[frame])
        self.frames.configure(values=frames)
        if self.frame.get() not in frames:
            self.frame.set('0')
        self.key,self.image=key,image.convert('RGBA')
        self.selection=None
        self.undo.clear()
        self.redo.clear()
        self.tool_selected()
        self.paint()

    def model_footprint(self):
        model = place_model(self.asset.get(), (0, 0), int(self.direction.get()))
        return [tuple(model_canvas_point(x, y) for x, y in ((l,t), (r,t), (r,b), (l,b)))
                for l,t,r,b in model.collision_bounds]

    def paint(self):
        if self.image is None:
            return
        scale=self.zoom.get()
        width,height=self.image.size
        model = self.group.get() in self.kinds[:2] and self.asset.get() in catalogue()
        footprint = self.model_footprint() if model and self.show_footprint.get() else []
        left, top, right, bottom = 0, 0, width, height
        for polygon in footprint:
            xs, ys = zip(*polygon)
            left, top = min(left, min(xs)-4), min(top, min(ys)-4)
            right, bottom = max(right, max(xs)+5), max(bottom, max(ys)+5)

        backdrop = Image.new('RGBA', (right-left, bottom-top), '#282f3b')
        draw = ImageDraw.Draw(backdrop)
        if model and self.iso_grid.get():
            draw_isometric_grid(draw, (left, top, right, bottom))
        else:
            draw.rectangle((-left, -top, width-1-left, height-1-top), fill='#343946')
            for y in range(0,height,8):
                for x in range((y//8%2)*8,width,16):
                    draw.rectangle((x-left, y-top, min(x+7,width-1)-left, min(y+7,height-1)-top),
                                   fill='#495262')
        backdrop.alpha_composite(self.image, (-left, -top))
        size = (backdrop.width*scale, backdrop.height*scale)
        self.photo=ImageTk.PhotoImage(backdrop.resize(size,Image.Resampling.NEAREST), master=self.window)
        self.canvas.delete('all')
        self.canvas.create_image(left*scale,top*scale,anchor='nw',image=self.photo)
        self.canvas.configure(scrollregion=(left*scale,top*scale,right*scale,bottom*scale))
        if self.grid.get() and scale>=4:
            for x in range(0,width*scale,scale):
                self.canvas.create_line(x,0,x,height*scale,fill='#6d7585',stipple='gray50')
            for y in range(0,height*scale,scale):
                self.canvas.create_line(0,y,width*scale,y,fill='#6d7585',stipple='gray50')
        for polygon in footprint:
            self.canvas.create_polygon(*(value*scale for point in polygon for value in point),
                                       fill='#e5a646', stipple='gray12', outline='#ffd26d',
                                       width=2, tags='footprint')
        self.paint_selection()

    def paint_selection(self):
        self.canvas.delete('selection')
        if self.selection is None:
            return
        coords = tuple(value*self.zoom.get() for value in self.selection)
        self.canvas.create_rectangle(*coords, outline='#171824', width=3, tags='selection')
        self.canvas.create_rectangle(*coords, outline='#ffffff', dash=(4, 3), tags='selection')

    def deselect(self):
        if self.selection is None:
            return
        if self.tool.get() == 'Select':
            self.start = self.stroke = self.selection_origin = None
        self.selection = None
        self.paint_selection()

    def choose_zoom(self):
        self.set_zoom(int(self.zoom_choice.get()[:-1])//100)

    def step_zoom(self,step,event=None):
        index=self.magnifications.index(self.zoom.get())+step
        index=max(0,min(index,len(self.magnifications)-1))
        self.set_zoom(self.magnifications[index],event)

    def wheel_zoom(self,event):
        self.step_zoom(1 if event.num==4 or event.delta>0 else -1,event)
        return 'break'

    def set_zoom(self,scale,event=None):
        if self.image is None or scale==self.zoom.get():
            return
        anchor_x=event.x if event else self.canvas.winfo_width()/2
        anchor_y=event.y if event else self.canvas.winfo_height()/2
        old_scale=self.zoom.get()
        x=self.canvas.canvasx(anchor_x)/old_scale
        y=self.canvas.canvasy(anchor_y)/old_scale
        self.zoom.set(scale)
        self.zoom_choice.set(f'{scale*100}%')
        self.paint()
        left, top, right, bottom = map(int, self.canvas.cget('scrollregion').split())
        self.canvas.xview_moveto((x*scale-anchor_x-left)/(right-left))
        self.canvas.yview_moveto((y*scale-anchor_y-top)/(bottom-top))

    def point(self,event,clamp=False):
        z=self.zoom.get()
        x, y = int(self.canvas.canvasx(event.x)//z), int(self.canvas.canvasy(event.y)//z)
        if clamp:
            return max(0,min(self.image.width-1,x)), max(0,min(self.image.height-1,y))
        if 0<=x<self.image.width and 0<=y<self.image.height:
            return x,y
        return None

    def set_colour(self,colour):
        self.colour=colour
        self.swatch.configure(bg=colour)

    def choose_colour(self):
        _,colour=colorchooser.askcolor(self.colour,parent=self.window)
        if colour:
            self.set_colour(colour)

    def sample(self,event):
        if self.image:
            point = self.point(event)
            if point is None:
                return
            r,g,b,a=self.image.getpixel(point)
            if a:
                self.set_colour(f'#{r:02x}{g:02x}{b:02x}')
                self.status.set(f'Sampled {self.colour.upper()}')

    def remember(self):
        self.undo.append((self.image.copy(), self.selection))
        self.undo=self.undo[-30:]
        self.redo.clear()
        self.dirty=True

    def begin(self,event):
        if self.image is None:
            return
        self.canvas.focus_set()
        tool=self.tool.get()
        pt=self.point(event)
        if pt is None:
            if tool=='Select':
                self.deselect()
            return
        if tool=='Eyedropper':
            self.sample(event)
            return
        self.start=self.last=pt
        if tool=='Select':
            if self.selection:
                left, top, right, bottom = self.selection
                if left <= pt[0] < right and top <= pt[1] < bottom:
                    self.selection_origin = self.selection
                    return
            self.drag(event)
            return
        self.remember()
        self.stroke=self.image.copy()
        if tool=='Fill':
            ImageDraw.floodfill(self.image,pt,ImageColor.getcolor(self.colour,'RGBA'))
        self.drag(event)

    def drag(self,event):
        if self.start is None:
            return
        pt=self.point(event,clamp=True)
        tool=self.tool.get()
        if tool=='Select' and self.selection_origin is not None:
            self.move_selection(pt)
            return
        box=(*map(min,zip(self.start,pt)),*map(max,zip(self.start,pt)))
        if tool=='Select':
            self.selection=(box[0],box[1],box[2]+1,box[3]+1)
            self.paint_selection()
            return
        elif tool in ('Pencil','Eraser'):
            fill=self.colour if tool=='Pencil' else (0,0,0,0)
            size=self.brush.get()
            draw=ImageDraw.Draw(self.image)
            draw.line((self.last,pt),fill=fill,width=size)
            x,y=pt[0]-size//2,pt[1]-size//2
            draw.rectangle((x,y,x+size-1,y+size-1),fill=fill)
        elif tool!='Fill':
            self.image=self.stroke.copy()
            draw=ImageDraw.Draw(self.image)
            if tool=='Line':
                draw.line((self.start,pt),fill=self.colour,width=self.brush.get())
            else:
                shape=draw.rectangle if tool=='Rectangle' else draw.ellipse
                shape(box,fill=self.colour if self.filled.get() else None,outline=self.colour,width=self.brush.get())
        self.last=pt
        self.paint()

    def move_selection(self, point):
        left, top, right, bottom = self.selection_origin
        dx = max(-left, min(self.image.width-right, point[0]-self.start[0]))
        dy = max(-top, min(self.image.height-bottom, point[1]-self.start[1]))
        if self.stroke is None:
            if dx == dy == 0:
                return
            self.remember()
            self.stroke = self.image
        self.image = self.stroke.copy()
        if dx or dy:
            pixels = self.stroke.crop(self.selection_origin)
            self.image.paste((0,0,0,0), self.selection_origin)
            self.image.alpha_composite(pixels, (left+dx, top+dy))
        self.selection = (left+dx, top+dy, right+dx, bottom+dy)
        self.paint()

    def finish(self,event):
        if self.start is not None:
            self.drag(event)
        self.start=self.stroke=self.selection_origin=None

    def undo_edit(self):
        if self.undo:
            self.redo.append((self.image, self.selection))
            self.image, self.selection=self.undo.pop()
            self.dirty=True
            self.paint()

    def redo_edit(self):
        if self.redo:
            self.undo.append((self.image, self.selection))
            self.image, self.selection=self.redo.pop()
            self.dirty=True
            self.paint()

    def box(self):
        return self.selection or (0,0,*self.image.size)

    def copy(self):
        if self.image is not None:
            self.clipboard=self.image.crop(self.box())

    def cut(self):
        self.copy()
        self.clear()

    def paste(self):
        if self.image is not None and self.clipboard is not None:
            self.remember()
            self.image.paste(self.clipboard,self.box()[:2])
            self.paint()

    def clear(self):
        if self.image is not None:
            self.remember()
            self.image.paste((0,0,0,0),self.box())
            self.paint()

    def transform(self,method):
        if self.image is not None:
            self.remember()
            box=self.box()
            sprite=self.image.crop(box).transpose(method)
            self.image.paste((0,0,0,0),box)
            self.image.paste(sprite,box[:2])
            self.paint()

    def import_image(self):
        if self.image is None:
            return
        path=filedialog.askopenfilename(parent=self.window,filetypes=[('PNG','*.png')])
        if not path:
            return
        try:
            with Image.open(path) as source:
                if source.size!=self.image.size:
                    raise ValueError(f'Expected {self.image.width} × {self.image.height} pixels.')
                image=source.convert('RGBA')
        except (OSError,ValueError) as error:
            messagebox.showerror('Import artwork',str(error),parent=self.window)
            return
        self.remember()
        self.image=image
        self.paint()

    def export_image(self):
        if self.image is None:
            return
        path=filedialog.asksaveasfilename(parent=self.window,defaultextension='.png',filetypes=[('PNG','*.png')])
        if path:
            self.image.save(path)

    def apply(self):
        if not self.dirty:
            return
        self.editor.remember()
        self.editor.design.setdefault('art',{}).setdefault('images',{})[self.key]=encode(self.image)
        self.dirty=False
        self.editor.art_changed()
        self.status.set('Applied to the design. Save the design before building.')

    def add_model(self):
        kind='wall' if self.group.get()=='Wall objects' else 'floor'
        request = CollisionDialog(self.window, (2, .3) if kind=='wall' else (1, 1)).result
        if request is None:
            return
        name, size = request
        self.apply()
        self.editor.remember()
        self.editor.design.setdefault('art',{}).setdefault('models',{})[name]={'kind':kind,'size':list(size)}
        self.editor.art_changed()
        self.group.set('Wall objects' if kind=='wall' else 'Objects')
        self.asset.set(name)
        self.list_assets()

    def edit_collision(self):
        self.editor.edit_collision(self.asset.get(), self.window)

    def delete_asset(self):
        if not self.key:
            return
        name=self.asset.get()
        art=self.editor.design.get('art',{})
        models=art.get('models',{})
        if name in models and self.group.get() in self.kinds[:2]:
            if any(item['model']==name for room in self.editor.design['rooms'] for item in room['items']):
                messagebox.showerror('Delete object','Remove this asset from its rooms first.',parent=self.window)
                return
            if not messagebox.askyesno('Delete object',f'Delete all four views of {name}?',parent=self.window):
                return
            self.editor.remember()
            del models[name]
            if 'collisions' in art:
                art['collisions'].pop(name, None)
                if not art['collisions']:
                    del art['collisions']
            for view in range(4): art.get('images',{}).pop(f'object/{name}/{view}',None)
        elif self.key in art.get('images',{}):
            self.editor.remember()
            del art['images'][self.key]
        else:
            return
        self.dirty=False
        self.editor.art_changed()
        self.list_assets()

    def place(self):
        if self.group.get() in self.kinds[:2]:
            self.apply()
            if self.image.getbbox():
                self.editor.place_model(self.asset.get(),int(self.direction.get()))

    def close(self):
        self.apply()
        self.window.destroy()
