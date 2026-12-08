"""Native Linux Tk room editor for L.A. PI Story."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox, ttk

from PIL import Image, ImageDraw, ImageTk

from design import (
    DESIGN_PATH, FLOORS, WALLS, MAX_MOVABLE, MODELS,
    ammo_icon, catalogue, compiled, cropped, default_collision_size, doors, fits_floor, from_item, overlap,
    pistol_bounds, render, snap,
    span_needed, thumbnail, wall_object, model_sprite,
)
from evidence import ICONS, LOCKS, graphic
from pushables import blocked_floor, resolve_clue
from room_cast_editor import RoomCastEditor
from office import world_tile, floor_bounds, room_point, room_barriers, screen_to_world, spawn_tile, tile_point
from venues import reachable
import rooms
from investigation import ACTIONS, CATEGORIES

DIRECTIONS = ("SE", "NW", "SW", "NE")


def open_spot(room, items, model, rotation):
    """Find a visible, unoccupied spot that keeps doorways usable."""
    occupied = [*doors(room), *(bounds for item in items if not cropped(room,item)
                               for bounds in from_item(room,item).collision_bounds)]
    if room == 0:
        occupied.append(pistol_bounds())
    item = {"model":model,"x":0,"y":0,"rotation":rotation,"weight":9}
    prop = from_item(room,item)
    shapes = prop.collision_bounds
    x0,y0,x1,y1 = prop.silhouette_bounds
    required = span_needed(room)
    start = spawn_tile() if room==0 else None
    left,top,right,bottom=floor_bounds(room)
    mid_x,mid_y=(left+right)/2,(top+bottom)/2
    grid=[(x/2,y/2) for x in range(int(left*2),int(right*2)+1)
                    for y in range(int(top*2),int(bottom*2)+1)]
    if wall_object(model):
        axis=1-rotation%2
        middle=(mid_x,mid_y)
        grid.sort(key=lambda xy:(xy[axis],abs(xy[1-axis]-middle[1-axis])))
    else:
        grid.sort(key=lambda xy:(xy[0]-mid_x)**2+(xy[1]-mid_y)**2)
    for x,y in grid:
        if not fits_floor(room,(x0+x,y0+y,x1+x,y1+y)):
            continue
        shifted = [(left+x,top+y,right+x,bottom+y) for left,top,right,bottom in shapes]
        if any(not fits_floor(room,rect)
               or any(overlap(rect,other,.08) for other in occupied) for rect in shifted):
            continue
        barriers = room_barriers(room,(*occupied,*shifted))
        if required <= reachable(room,barriers,start):
            return {**item,"x":x,"y":y}
    return None


def scroll(parent, widget, row=0, column=0):
    bar = ttk.Scrollbar(parent, command=widget.yview)
    widget.configure(yscrollcommand=bar.set)
    widget.grid(row=row,column=column,sticky="nsew")
    bar.grid(row=row,column=column+1,sticky="ns")
    return widget


class Editor:
    def __init__(self, root, path):
        self.root = root
        self.path = Path(path)
        self.design = json.loads(self.path.read_text())
        self.active = 0
        self.selected = None
        self.pending_clue = None
        self.pending_ammo = False
        self.pending_actor = None
        self.clue_id = 0
        self.rotation = 0
        self.room_ids = []
        self.drag = None
        self.zoom = 1.0
        self.dirty = False
        self.history = []
        self.graph_needs_refresh = True
        self.root.title("L.A. PI Story · Room Editor")
        self.root.minsize(1090,660)
        self.root.protocol("WM_DELETE_WINDOW",self.close)
        self.root.bind("<Control-s>",lambda e:self.save())
        self.root.bind("<Control-z>",lambda e:self.undo())
        self.root.bind("<Control-o>",lambda e:self.open())
        self.root.bind("<Delete>",lambda e:self.delete_item() if e.widget in (self.canvas,self.placed) else None)
        self.icon = tk.PhotoImage(width=32,height=32)
        self.icon.put("#212330",to=(0,0,32,32))
        self.icon.put("#c49b60",to=(7,5,25,26))
        self.icon.put("#343648",to=(10,8,22,26))
        self.icon.put("#e5bc78",to=(18,17,20,19))
        self.root.iconphoto(True,self.icon)
        for name in ("TkDefaultFont","TkTextFont","TkMenuFont","TkHeadingFont"):
            tkfont.nametofont(name).configure(family="DejaVu Sans",size=10)
        self.create_ui()
        self.refresh()

    def create_ui(self):
        toolbar=ttk.Frame(self.root,padding=7)
        toolbar.pack(fill="x")
        for text,fn in (("Open design",self.open),("Save",self.save),("Save as…",lambda:self.save(True)),
                        ("Undo",self.undo),("Pixel artwork",self.open_art),("Validate",self.validate),("Build game",self.build)):
            ttk.Button(toolbar,text=text,command=fn).pack(side="left",padx=2)
        self.status=tk.StringVar()
        ttk.Label(toolbar,textvariable=self.status).pack(side="right",padx=6)

        pane=ttk.Panedwindow(self.root,orient="horizontal")
        pane.pack(fill="both",expand=True,padx=7,pady=(0,7))
        left=ttk.Frame(pane,padding=6)
        main=ttk.Frame(pane)
        right=ttk.Frame(pane,padding=6)
        pane.add(left,weight=1)
        pane.add(main,weight=4)
        pane.add(right,weight=1)

        left.columnconfigure(0,weight=1)
        left.rowconfigure(2,weight=1)
        ttk.Label(left,text="Rooms").grid(row=0,column=0,sticky="w")
        self.search=tk.StringVar()
        ttk.Entry(left,textvariable=self.search,width=24).grid(row=1,column=0,sticky="ew",pady=4)
        self.search.trace_add("write",lambda *_:self.refresh_list())
        self.list=scroll(left,tk.Listbox(left,width=25,exportselection=False),2)
        self.list.bind("<<ListboxSelect>>",self.pick_room)
        buttons=ttk.Frame(left)
        buttons.grid(row=3,column=0,pady=7,sticky="w")
        ttk.Button(buttons,text="Add room",command=self.add_room).pack(side="left")
        ttk.Button(buttons,text="Remove",command=self.delete_room).pack(side="left",padx=2)

        self.tabs=ttk.Notebook(main)
        self.tabs.pack(fill="both",expand=True)
        edit=ttk.Frame(self.tabs,padding=6)
        graph=ttk.Frame(self.tabs,padding=6)
        self.tabs.add(edit,text="Room")
        self.tabs.add(graph,text="Connections")
        self.clue_tab=ttk.Frame(self.tabs,padding=8)
        self.tabs.add(self.clue_tab,text="Clues")
        self.create_clue_tab()
        self.cast_tab=RoomCastEditor(self.tabs,self)
        self.tabs.add(self.cast_tab,text="Characters")
        self.case_tab=ttk.Frame(self.tabs,padding=8)
        self.tabs.add(self.case_tab,text="Case")
        self.create_case_tab()
        self.room_tab=edit
        self.previous_tab=None
        self.tabs.bind("<<NotebookTabChanged>>",self.tab_changed)

        form=ttk.Frame(edit)
        form.pack(fill="x",pady=(0,4))
        self.fields={}
        for i,(key,caption,choices) in enumerate((("name","Room name",None),("district","District",rooms.SCENES),
                                                   ("wall","Walls",tuple(WALLS)),("floor","Floor",FLOORS))):
            row,col=divmod(i,2)
            ttk.Label(form,text=caption).grid(row=row,column=col*2,sticky="w",padx=(0,3),pady=2)
            value=tk.StringVar()
            self.fields[key]=value
            widget=ttk.Combobox(form,textvariable=value,values=choices,state="readonly",width=20) if choices else ttk.Entry(form,textvariable=value,width=23)
            widget.grid(row=row,column=col*2+1,sticky="ew",padx=(0,8),pady=2)
            form.columnconfigure(col*2+1,weight=1)
            if choices:
                widget.bind("<<ComboboxSelected>>",lambda e,k=key:self.change_field(k))
            else:
                widget.bind("<Return>",lambda e:self.change_field("name"))
                widget.bind("<FocusOut>",lambda e:self.change_field("name"))

        size_row=ttk.Frame(edit)
        size_row.pack(fill="x",pady=(0,4))
        self.grid_fields=[tk.StringVar(),tk.StringVar()]
        for axis,label in enumerate(("X tiles","Y tiles")):
            ttk.Label(size_row,text=label).pack(side="left",padx=(0,4))
            control=ttk.Combobox(size_row,textvariable=self.grid_fields[axis],width=4,
                                 values=rooms.DIMENSIONS,state="readonly")
            control.pack(side="left",padx=(0,10))
            control.bind("<<ComboboxSelected>>",lambda _:self.change_dimensions())

        self.show_grid=tk.BooleanVar(value=False)
        ttk.Checkbutton(size_row,text="Show tile grid",variable=self.show_grid,command=self.paint).pack(side="left")
        ttk.Button(size_row,text="Place ammo",command=self.place_ammo).pack(side="left",padx=4)
        ttk.Button(size_row,text="Remove ammo",command=self.remove_ammo).pack(side="left")

        self.canvas=tk.Canvas(edit,width=640,height=416,background="#181824",highlightthickness=0)
        self.canvas.pack(fill="both",expand=True)
        self.canvas.bind("<ButtonPress-1>",self.pick_at)
        self.canvas.bind("<B1-Motion>",self.drag_at)
        self.canvas.bind("<ButtonRelease-1>",self.release_at)
        self.canvas.bind("<Configure>",lambda _:self.paint())
        self.instruction=ttk.Label(edit,text="Select or drag an item on the floor.")
        self.instruction.pack(anchor="w",pady=4)
        dframe=ttk.LabelFrame(edit,text="Doors",padding=4)
        dframe.pack(fill="x")
        self.door_labels=[]
        for d,name in enumerate(DIRECTIONS):
            self.door_labels.append(ttk.Button(dframe,text=name,command=lambda direction=d:self.link_dialog(direction)))
            self.door_labels[-1].grid(row=d//2,column=d%2,sticky="ew",padx=2,pady=2)
            dframe.columnconfigure(d%2,weight=1)

        nav=ttk.Frame(graph)
        nav.pack(fill="x")
        ttk.Button(nav,text="−",width=4,command=lambda:self.rescale(0.8)).pack(side="left")
        ttk.Button(nav,text="+",width=4,command=lambda:self.rescale(1.25)).pack(side="left")
        ttk.Button(nav,text="Find selected room",command=self.find_active).pack(side="left",padx=4)
        ttk.Label(nav,text="Double-click a room to edit it").pack(side="right")
        body=ttk.Frame(graph)
        body.pack(fill="both",expand=True)
        body.rowconfigure(0,weight=1)
        body.columnconfigure(0,weight=1)
        self.graph=scroll(body,tk.Canvas(body,background="#1c2430",highlightthickness=0),0)
        gx=ttk.Scrollbar(body,orient="horizontal",command=self.graph.xview)
        gx.grid(row=1,column=0,sticky="ew")
        self.graph.configure(xscrollcommand=gx.set)
        self.graph.bind("<ButtonPress-2>",lambda e:self.graph.scan_mark(e.x,e.y))
        self.graph.bind("<B2-Motion>",lambda e:self.graph.scan_dragto(e.x,e.y,gain=1))

        right.columnconfigure(0,weight=1)
        right.rowconfigure(2,weight=2)
        right.rowconfigure(7,weight=1)
        ttk.Label(right,text="Object catalogue").grid(row=0,column=0,sticky="w")
        self.filter=tk.StringVar()
        ttk.Entry(right,textvariable=self.filter,width=20).grid(row=1,column=0,sticky="ew",pady=4)
        self.filter.trace_add("write",lambda *_:self.refresh_catalogue())
        self.catalogue=scroll(right,tk.Listbox(right,height=10,width=23,exportselection=False),2)
        self.catalogue.bind("<<ListboxSelect>>",self.choose_model)
        self.catalogue.bind("<Return>",self.place_item)
        self.preview=ttk.Label(right,anchor="center")
        self.preview.grid(row=3,column=0,sticky="ew",pady=4)
        opts=ttk.Frame(right)
        opts.grid(row=4,column=0,columnspan=2,pady=3,sticky="ew")
        self.place_button=ttk.Button(opts,text="Place in room",command=self.place_item)
        self.place_button.pack(fill="x",pady=(0,2))
        ttk.Button(opts,text="Rotate preview",command=self.rotate_preview).pack(fill="x")
        ttk.Separator(right).grid(row=5,column=0,sticky="ew",pady=6)
        ttk.Label(right,text="Items in this room").grid(row=6,column=0,sticky="w")
        self.placed=scroll(right,tk.Listbox(right,height=6,width=23,exportselection=False),7)
        self.placed.bind("<<ListboxSelect>>",self.choose_placed)
        opts=ttk.Frame(right)
        opts.grid(row=8,column=0,pady=4,sticky="w")
        self.weight=tk.StringVar(value="9")
        ttk.Label(opts,text="Weight").pack(side="left")
        ttk.Combobox(opts,textvariable=self.weight,values=tuple(str(i) for i in range(1,10)),
                     width=3,state="readonly").pack(side="left",padx=4)
        opts.winfo_children()[-1].bind("<<ComboboxSelected>>",lambda e:self.change_weight())
        ttk.Label(opts,text="1 light · 9 fixed").pack(side="left")
        opts=ttk.Frame(right)
        opts.grid(row=9,column=0,sticky="w")
        ttk.Button(opts,text="Rotate item",command=self.rotate_item).pack(side="left")
        ttk.Button(opts,text="Remove",command=self.delete_item).pack(side="left",padx=3)
        self.collision_button=ttk.Button(right,text="Collision size…",command=self.edit_placed_collision)
        self.collision_button.grid(row=10,column=0,sticky="ew")
        self.refresh_catalogue()

    def create_clue_tab(self):
        tab=self.clue_tab
        tab.columnconfigure(2,weight=1)
        tab.rowconfigure(0,weight=1)
        self.clue_list=scroll(tab,tk.Listbox(tab,width=26,exportselection=False))
        self.clue_list.bind("<<ListboxSelect>>",self.select_clue)
        form=ttk.Frame(tab,padding=(12,0,0,0))
        form.grid(row=0,column=2,sticky="nsew")
        form.columnconfigure(1,weight=1)
        self.clue_vars={key:tk.StringVar() for key in ("name","note","icon","lock","room","x","y","chapter","action","category")}
        self.clue_required=tk.BooleanVar()
        self.clue_auto=tk.BooleanVar()
        self.clue_preview=ttk.Label(form)
        self.clue_preview.grid(row=0,column=0,columnspan=2,pady=5)
        for row,(key,label,choices) in enumerate((
            ("name","Name",None),("note","Case note",None),("icon","Artwork",ICONS),
            ("lock","Requires",LOCKS),("room","Room",()),
        ),1):
            ttk.Label(form,text=label).grid(row=row,column=0,sticky="w",padx=(0,8),pady=5)
            var=self.clue_vars[key]
            if choices is None:
                widget=ttk.Entry(form,textvariable=var,width=35)
            else:
                widget=ttk.Combobox(form,textvariable=var,values=choices,width=24,state="readonly")
            widget.grid(row=row,column=1,sticky="ew")
            if key=="room":
                self.clue_rooms=widget
            if key=="icon":
                widget.bind("<<ComboboxSelected>>",lambda _:self.update_clue_graphic())
        ttk.Checkbutton(form,text="Required to finish the case",variable=self.clue_required).grid(
            row=6,column=0,columnspan=2,sticky="w",pady=4)
        ttk.Checkbutton(form,text="Choose a free tile automatically",variable=self.clue_auto,
                        command=self.clue_toggle_tile).grid(row=7,column=0,columnspan=2,sticky="w",pady=4)
        coordinates=ttk.Frame(form)
        coordinates.grid(row=8,column=0,columnspan=2,sticky="w",pady=4)
        self.clue_coordinates=[]
        for key in ("x","y"):
            ttk.Label(coordinates,text=f"{key.upper()} tile").pack(side="left",padx=(0,4))
            widget=ttk.Spinbox(coordinates,from_=0,to=10,width=4,textvariable=self.clue_vars[key])
            widget.pack(side="left",padx=(0,12))
            self.clue_coordinates.append(widget)
        buttons=ttk.Frame(form)
        buttons.grid(row=9,column=0,columnspan=2,sticky="w",pady=7)
        ttk.Button(buttons,text="Apply clue",command=self.apply_clue_form).pack(side="left",padx=(0,5))
        ttk.Button(buttons,text="Place on floor…",command=self.pick_clue_tile).pack(side="left")
        ttk.Label(form,text="Choose a room and tile, or place the clue by clicking the room preview.",
                  wraplength=310,justify="left").grid(row=10,column=0,columnspan=2,sticky="w",pady=5)

        self.clue_case_fields=[]
        for row,key,label,choices in ((11,"chapter","Chapter",range(1,17)),
                                       (12,"action","Interaction",ACTIONS),
                                       (13,"category","Notebook category",CATEGORIES)):
            caption=ttk.Label(form,text=label)
            caption.grid(row=row,column=0,sticky="w")
            control=ttk.Combobox(form,textvariable=self.clue_vars[key],values=tuple(choices),state="readonly")
            control.grid(row=row,column=1,sticky="ew",pady=3)
            self.clue_case_fields.extend((caption,control))

    def create_case_tab(self):
        toolbar=ttk.Frame(self.case_tab)
        toolbar.pack(fill="x")
        self.case_section=tk.StringVar(value="chapters")
        selector=ttk.Combobox(toolbar,textvariable=self.case_section,state="readonly",
            values=("chapters","deductions","people","events","endings","locations",
                    "building_access","fire","interactions","title","exchange_room","baggage_room","room cast and access"))
        selector.pack(side="left")
        selector.bind("<<ComboboxSelected>>",lambda _:self.show_case_section())
        ttk.Button(toolbar,text="Apply section",command=self.apply_case_section).pack(side="left",padx=4)
        ttk.Label(self.case_tab,text="Clue and room IDs in these records start at 0.",
                  wraplength=500).pack(anchor="w",pady=5)
        panel=ttk.Frame(self.case_tab)
        panel.pack(fill="both",expand=True)
        panel.columnconfigure(0,weight=1)
        panel.rowconfigure(0,weight=1)
        self.case_text=scroll(panel,tk.Text(panel,width=54,wrap="word"))

    def show_case_section(self):
        self.case_text.delete("1.0","end")
        case=self.design.get("case")
        section=self.case_section.get()
        if case is None:
            self.case_text.insert("1.0","Open a case-enabled design to edit the investigation.")
            return
        value=case.get(section)
        if section=="room cast and access":
            value={key:self.entry().get(key,default) for key,default in (("chapter",1),("actors",[]),("music",False))}
        self.case_text.insert("1.0",json.dumps(value,indent=2,ensure_ascii=False))

    def apply_case_section(self):
        if "case" not in self.design:
            return
        trial=copy.deepcopy(self.design)
        try:
            value=json.loads(self.case_text.get("1.0","end"))
            section=self.case_section.get()
            if section=="room cast and access":
                room=next(row for row in trial["rooms"] if row["id"]==self.active)
                for key in ("chapter","actors","music"):
                    room[key]=value[key]
            else:
                trial["case"][section]=value
            rooms.apply_design(trial)
        except (ValueError,TypeError,KeyError,IndexError) as error:
            self.sync()
            messagebox.showerror("Case section needs changes",str(error))
            return
        self.remember()
        self.design=trial
        self.refresh()

    def clue_toggle_tile(self):
        for widget in self.clue_coordinates:
            widget.configure(state="disabled" if self.clue_auto.get() else "normal")

    def update_clue_graphic(self):
        icon=graphic(self.clue_vars["icon"].get())
        self.clue_photo=ImageTk.PhotoImage(icon.resize((72,72),Image.Resampling.NEAREST))
        self.clue_preview.configure(image=self.clue_photo)

    def refresh_clues(self):
        self.clue_list.delete(0,"end")
        for row in self.design["clues"]:
            self.clue_list.insert("end",f"{row['id']+1:02}  {row['name']}")
        self.clue_list.selection_set(self.clue_id)
        self.clue_list.see(self.clue_id)
        self.show_clue()

    def select_clue(self, _):
        selection=self.clue_list.curselection()
        if selection and selection[0]!=self.clue_id:
            self.clue_id=selection[0]
            self.show_clue()

    def show_clue(self):
        clue=self.design["clues"][self.clue_id]
        self.clue_room_labels={None:"Unplaced",**{room["id"]:f'{room["name"]} [{room["id"]}]'
                                                  for room in self.design["rooms"]}}
        self.clue_rooms.configure(values=tuple(self.clue_room_labels.values()))
        for key in ("name","note","icon","lock"):
            self.clue_vars[key].set(clue[key])
        for widget in self.clue_case_fields:
            widget.grid() if "case" in self.design else widget.grid_remove()
        for key,value in (("chapter",1),("action","inspect"),("category","Evidence")):
            self.clue_vars[key].set(clue.get(key,value))
        self.clue_vars["room"].set(self.clue_room_labels[clue["room"]])
        self.clue_required.set(clue["required"])
        self.clue_auto.set(clue["tile"] is None)
        for key,value in zip(("x","y"),clue["tile"] or (0,0)):
            self.clue_vars[key].set(str(value))
        self.clue_toggle_tile()
        self.update_clue_graphic()

    def tab_changed(self, _):
        current=self.tabs.select()
        previous=self.previous_tab
        self.previous_tab=current
        if current==str(self.room_tab):
            if previous==str(self.clue_tab) and self.pending_clue is None and not self.apply_clue_form():
                self.tabs.select(self.clue_tab)
                return
            self.paint()
        elif self.tabs.index(current)==1:
            self.refresh_graph()

    def apply_clue_form(self, click=False):
        old=self.design["clues"][self.clue_id]
        room=next(key for key,label in self.clue_room_labels.items()
                  if label==self.clue_vars["room"].get())
        if click and room is None:
            room=self.active
        updated={**old,**{key:self.clue_vars[key].get().strip() for key in ("name","note","icon","lock")},
                 "room":room,"required":self.clue_required.get(),"tile":None}
        try:
            if "case" in self.design:
                updated.update(chapter=int(self.clue_vars["chapter"].get()),action=self.clue_vars["action"].get(),
                               category=self.clue_vars["category"].get())
            if room is not None and not click and not self.clue_auto.get():
                updated["tile"]=[int(self.clue_vars[key].get()) for key in ("x","y")]
            if click:
                occupied=any(clue["id"]!=self.clue_id and clue["room"]==room
                             for clue in self.design["clues"])
                if occupied:
                    raise ValueError("This room already has a clue. Choose a different room or move that clue.")
            else:
                self.set_clue(self.clue_id,updated)
        except (ValueError,KeyError) as error:
            messagebox.showerror("Clue could not be placed",str(error))
            return False
        if click:
            self.select_room(room)
            self.pending_clue=(self.clue_id,updated)
            self.tabs.select(self.room_tab)
            self.instruction.configure(text="Click the tile where the clue should appear.")
        return True

    def pick_clue_tile(self):
        self.apply_clue_form(click=True)

    def set_clue(self, clue_id, updated):
        old=self.design["clues"][clue_id]
        if old==updated:
            return
        trial={**self.design,"clues":self.design["clues"].copy()}
        trial["clues"][clue_id]=updated
        try:
            rooms.apply_design(trial)
            compiled.cache_clear()
            if updated["room"] is not None:
                index=next(i for i,spec in enumerate(rooms.ROOM_SPECS) if spec["id"]==updated["room"])
                resolve_clue(index)
        except (ValueError,KeyError):
            self.sync()
            raise
        self.remember()
        self.design=trial
        self.refresh()

    def entry(self):
        return next(row for row in self.design["rooms"] if row["id"]==self.active)

    def sync(self):
        rooms.apply_design(self.design)
        compiled.cache_clear()
        self.design["clues"]=copy.deepcopy(rooms.EVIDENCE)
        self.index=next(i for i,row in enumerate(rooms.ROOM_SPECS) if row["id"]==self.active)
        self.cast_preview=None

    def open_art(self):
        from pixel_editor import PixelEditor
        if hasattr(self,"pixel_editor") and self.pixel_editor.window.winfo_exists():
            self.pixel_editor.window.lift()
        else:
            self.pixel_editor=PixelEditor(self)

    def art_changed(self):
        thumbnail.cache_clear()
        self.refresh()
        self.refresh_catalogue()

    def edit_collision(self, model, parent):
        from pixel_editor import CollisionDialog

        current = self.design.get("art", {}).get("collisions", {}).get(model)
        size = default_collision_size(model) if current is None else current
        request = CollisionDialog(parent, size, model, customized=current is not None).result
        if request is None:
            return
        _, size = request
        if (None if size is None else list(size)) == current:
            return
        self.remember()
        art = self.design.setdefault("art", {})
        if size is None:
            del art["collisions"][model]
            if not art["collisions"]:
                del art["collisions"]
        else:
            art.setdefault("collisions", {})[model] = list(size)
        self.refresh()
        self.repaint_pixel_art()
        self.instruction.configure(text=f"Updated the collision footprint for {model}.")

    def repaint_pixel_art(self):
        if hasattr(self,"pixel_editor") and self.pixel_editor.window.winfo_exists():
            self.pixel_editor.paint()

    def edit_placed_collision(self):
        if self.selected is not None:
            self.edit_collision(self.entry()["items"][self.selected]["model"], self.root)

    def place_ammo(self):
        self.pending_clue=None
        self.pending_actor=None
        self.pending_ammo=True
        self.instruction.configure(text="Click a walkable tile to place a six-round refill.")

    def remove_ammo(self):
        if "ammo" in self.entry():
            self.remember()
            del self.entry()["ammo"]
            self.refresh()

    def set_ammo(self, tile):
        clue=resolve_clue(self.index)
        _,_,_,fixed,movable=compiled(self.index)
        start=spawn_tile() if self.index==0 else None
        if tile==clue or tile in span_needed(self.index) or tile not in reachable(
                self.index,blocked_floor(self.index,fixed,movable),start):
            self.instruction.configure(text="Choose a free tile away from clues and doors.")
            return
        self.remember()
        self.entry()["ammo"]=list(tile)
        self.pending_ammo=False
        self.refresh()
        self.instruction.configure(text="Placed a six-round refill.")

    def cast_routes(self):
        from cast import patrols
        clue=resolve_clue(self.index)
        if clue is not None:
            rooms.EVIDENCE_TILES[self.index]=clue
        _,_,_,fixed,movable=compiled(self.index)
        return patrols(self.index,blocked_floor(self.index,fixed,movable))

    def set_cast(self,actors):
        trial=copy.deepcopy(self.design)
        room=next(row for row in trial["rooms"] if row["id"]==self.active)
        room["actors"]=actors
        try:
            rooms.apply_design(trial)
            compiled.cache_clear()
            self.cast_routes()
        except (ValueError,KeyError,TypeError):
            self.sync()
            raise
        self.remember()
        self.design=trial
        self.refresh()

    def place_actor(self,index):
        self.pending_ammo=False
        self.pending_clue=None
        self.pending_actor=index
        self.tabs.select(self.room_tab)
        self.instruction.configure(text="Click a free floor tile for the character's spawn point.")

    def set_actor_tile(self,tile):
        index=self.pending_actor
        actors=copy.deepcopy(self.entry()["actors"])
        actors[index]["tile"]=list(tile)
        try:
            self.set_cast(actors)
        except (KeyError,ValueError) as error:
            self.instruction.configure(text=str(error))
            return
        self.pending_actor=None
        name=self.design["case"]["people"][actors[index]["person"]]["name"]
        self.instruction.configure(text=f"Placed {name} at tile {tile}.")

    def draw_cast(self,base):
        from cast import FIGURES
        from motion import cast_frames
        from pixel_assets import artwork
        if not self.entry().get("actors"):
            return
        if self.cast_preview is None:
            try:
                self.cast_preview=self.cast_routes()
            except ValueError:
                self.cast_preview=[]
        for sprite,route in self.cast_preview:
            index=FIGURES.index(sprite)
            figure=artwork(f"actor/Cast/{index}/0",cast_frames()[index][0])
            x,y=tile_point(self.index,*route[0])
            base.paste(figure,(x-figure.width//2,y-figure.height+2),figure)

    def remember(self):
        self.history.append((copy.deepcopy(self.design),self.active))
        self.history=self.history[-30:]
        self.dirty=True
        self.graph_needs_refresh=True

    def refresh(self):
        self.sync()
        self.root.title(f"{self.design.get('case',{}).get('title','L.A. PI Story')} · Room Editor")
        self.refresh_list()
        for key,var in self.fields.items():
            var.set(self.entry()[key])
        for value,count in zip(self.grid_fields,rooms.dimensions(self.index)):
            value.set(str(count))
        names={r["id"]:r["name"] for r in self.design["rooms"]}
        for d,target in enumerate(self.entry()["doors"]):
            span=len(rooms.exit_span(self.index,d))
            label=f"{names[target]} ({span})" if target in names else "Add exit…"
            self.door_labels[d].configure(text=f"{DIRECTIONS[d]}  {label}")
        self.refresh_items()
        self.refresh_clues()
        self.cast_tab.refresh()
        self.show_case_section()
        self.paint()
        self.status.set(f"{len(names)} rooms  ·  {self.path.name}{' *' if self.dirty else ''}")

    def refresh_list(self):
        self.list.delete(0,"end")
        self.room_ids=[]
        query=self.search.get().casefold()
        for row in self.design["rooms"]:
            if query in row["name"].casefold():
                self.room_ids.append(row["id"])
                self.list.insert("end",row["name"])
        if self.active in self.room_ids:
            i=self.room_ids.index(self.active)
            self.list.selection_set(i)
            self.list.see(i)

    def pick_room(self, _):
        selection=self.list.curselection()
        if selection:
            room=self.room_ids[selection[0]]
            if room==self.active:
                return
            if self.tabs.select()==str(self.clue_tab) and not self.apply_clue_form():
                self.refresh_list()
                return
            self.select_room(room)

    def select_room(self, id_):
        self.active=id_
        self.pending_clue=None
        self.pending_ammo=False
        self.pending_actor=None
        self.graph_needs_refresh=True
        self.selected=None
        self.drag=None
        self.instruction.configure(text="Select or drag an item on the floor.")
        self.refresh()

    def paint(self):
        if not hasattr(self,"index"):
            return
        if self.drag is None:
            self.current=render(self.index,self.entry(),with_movable=True)[0]
        else:
            spec=copy.deepcopy(self.entry())
            spec["items"][self.selected].update(self.drag)
            self.current=render(self.index,spec,with_movable=True)[0]
        base=self.current.copy()
        self.draw_cast(base)
        ammo=self.entry().get("ammo")
        if ammo is not None:
            x,y=tile_point(self.index,*ammo)
            marker=ammo_icon()
            base.paste(marker,(x-7,y-12),marker)
        clue=rooms.EVIDENCE_BY_ROOM.get(self.index)
        if clue is not None:
            try:
                tile=resolve_clue(self.index)
            except ValueError:
                tile=None
            if tile is not None:
                x,y=tile_point(self.index,*tile)
                icon=graphic(clue["icon"])
                base.paste(icon,(x-12,y-21),icon)

        if self.show_grid.get():
            cols,rows=rooms.dimensions(self.index)
            layer=ImageDraw.Draw(base)
            for x in range(cols):
                layer.line((tile_point(self.index,x,0),tile_point(self.index,x,rows-1)),fill="#6e92a8")
            for y in range(rows):
                layer.line((tile_point(self.index,0,y),tile_point(self.index,cols-1,y)),fill="#6e92a8")
        if self.selected is not None and self.selected<len(self.entry()["items"]):
            item={**self.entry()["items"][self.selected],**(self.drag or {})}
            if not cropped(self.index,item):
                layer=ImageDraw.Draw(base)
                for x0,y0,x1,y1 in from_item(self.index,item).collision_bounds:
                    points=[room_point(self.index,x,y,1) for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1))]
                    layer.line(points+points[:1],fill="#ffd26d",width=2)
        self.zoom_room=min(self.canvas.winfo_width()/320,self.canvas.winfo_height()/208)
        w,h=max(1,round(320*self.zoom_room)),max(1,round(208*self.zoom_room))
        self.preview_offset=((self.canvas.winfo_width()-w)//2,(self.canvas.winfo_height()-h)//2)
        self.room_photo=ImageTk.PhotoImage(base.resize((w,h),Image.Resampling.NEAREST))
        self.canvas.delete("all")
        self.canvas.create_image(*self.preview_offset,anchor="nw",image=self.room_photo)

    def world(self,x,y):
        ox,oy=self.preview_offset
        return tuple(round(c,2) for c in screen_to_world(self.index,
            (x-ox)/self.zoom_room,(y-oy)/self.zoom_room))

    def pick_at(self,e):
        self.canvas.focus_set()
        world_x,world_y=self.world(e.x,e.y)
        if self.pending_actor is not None:
            left,top,right,bottom=floor_bounds(self.index)
            if left<=world_x<=right and top<=world_y<=bottom:
                self.set_actor_tile(world_tile(self.index,world_x,world_y))
            return
        if self.pending_ammo:
            left,top,right,bottom=floor_bounds(self.index)
            if left<=world_x<=right and top<=world_y<=bottom:
                self.set_ammo(world_tile(self.index,world_x,world_y))
            return
        if self.pending_clue is not None:
            left,top,right,bottom=floor_bounds(self.index)
            if not (left<=world_x<=right and top<=world_y<=bottom):
                self.instruction.configure(text="Click inside the room floor to place the clue.")
                return
            clue_id,draft=self.pending_clue
            self.pending_clue=None
            updated={**draft,"tile":list(world_tile(self.index,world_x,world_y))}
            try:
                self.set_clue(clue_id,updated)
            except (ValueError,KeyError) as error:
                self.pending_clue=(clue_id,draft)
                messagebox.showerror("Clue could not be placed",str(error))
                return
            self.instruction.configure(text=f"Placed {updated['name']} at tile {tuple(updated['tile'])}.")
            return
        items=self.entry()["items"]
        if self.selected is not None and cropped(self.index,items[self.selected]):
            item=items[self.selected]
            location={"x":world_x,"y":world_y}
            if cropped(self.index,{**item,**location}):
                self.instruction.configure(text="Click a spot with enough space for the whole item.")
                return
            self.remember()
            item.update(location)
            self.refresh()
            self.instruction.configure(text=f"Moved {item['model']} back into the room.")
            return
        px=(e.x-self.preview_offset[0])/self.zoom_room
        py=(e.y-self.preview_offset[1])/self.zoom_room
        for i in sorted(range(len(self.entry()["items"])),
                        key=lambda i:room_point(self.index,*from_item(self.index,self.entry()["items"][i]).silhouette_bounds[2:])[1],reverse=True):
            item=items[i]
            if cropped(self.index,item):
                continue
            prop=from_item(self.index,item)
            x0,y0,x1,y1=prop.silhouette_bounds
            if not (x0<=world_x<=x1 and y0<=world_y<=y1):
                layer=Image.new("RGBA",(320,208))
                prop.draw(ImageDraw.Draw(layer),None)
                if not (0<=px<320 and 0<=py<208 and layer.getpixel((int(px),int(py)))[3]):
                    continue
            self.selected=i
            self.drag_origin=(world_x,world_y,item["x"],item["y"])
            self.refresh_items()
            self.paint()
            return
        self.selected=None
        self.refresh_items()
        self.paint()

    def drag_at(self,e):
        if self.selected is None or not hasattr(self,"drag_origin"):
            return
        x,y=self.world(e.x,e.y)
        a,b,base_x,base_y=self.drag_origin
        candidate={"x":round(base_x+x-a,2),"y":round(base_y+y-b,2)}
        item=self.entry()["items"][self.selected]
        if not cropped(self.index,{**item,**candidate}):
            self.drag=candidate
            self.paint()

    def release_at(self,_):
        if hasattr(self,"drag_origin"):
            del self.drag_origin
        if self.drag is not None and self.selected is not None:
            self.remember()
            self.entry()["items"][self.selected].update(self.drag)
            self.drag=None
            self.refresh()

    def refresh_catalogue(self):
        query=self.filter.get().casefold()
        self.available=[name for name in catalogue() if query in name.casefold()]
        self.catalogue.delete(0,"end")
        for name in self.available:self.catalogue.insert("end",name)
        self.place_button.configure(state="normal" if self.available else "disabled")
        if self.available:
            self.catalogue.selection_set(0)
            self.choose_model()
        else:
            self.preview.configure(image="")

    def choose_model(self,_=None):
        select=self.catalogue.curselection()
        if select:
            self.model=self.available[select[0]]
            sprite=thumbnail(self.model,self.rotation)
            art=Image.new("RGB",(116,84),"#252638")
            art.paste(sprite,((116-sprite.width)//2,(84-sprite.height)//2),sprite)
            self.thumb=ImageTk.PhotoImage(art)
            self.preview.configure(image=self.thumb)

    def rotate_preview(self):
        self.rotation=(self.rotation+1)%4
        self.choose_model()

    def place_item(self, _=None):
        selection = self.catalogue.curselection()
        if not selection:
            return
        self.place_model(self.available[selection[0]],self.rotation)

    def place_model(self,model,rotation):
        if not model_sprite(model,rotation).getbbox():
            self.instruction.configure(text="Draw this object's selected view in Pixel artwork first.")
            return
        items = self.entry()["items"]
        self.tabs.select(0)
        item = open_spot(self.index,items,model,rotation)
        if item is None:
            self.instruction.configure(text=f"No open spot for {model}. Move an item or try another rotation.")
            return
        self.remember()
        items.append(item)
        self.selected = len(items)-1
        self.drag = None
        self.refresh()
        self.instruction.configure(text=f"Placed {model}. Drag it to reposition.")
        self.canvas.focus_set()

    def refresh_items(self):
        self.collision_button.state(["!disabled"] if self.selected is not None else ["disabled"])
        self.placed.delete(0,"end")
        for prop in self.entry()["items"]:
            suffix=" · outside crop" if cropped(self.index,prop) else ""
            self.placed.insert("end",f'{prop["model"]}  ·  {prop["weight"]}{suffix}')
        if self.selected is not None and self.selected<len(self.entry()["items"]):
            self.placed.selection_set(self.selected)
            self.placed.see(self.selected)
            self.weight.set(str(self.entry()["items"][self.selected]["weight"]))

    def choose_placed(self,_):
        select=self.placed.curselection()
        if select:
            self.selected=select[0]
            self.collision_button.state(["!disabled"])
            item=self.entry()["items"][self.selected]
            self.weight.set(str(item["weight"]))
            if cropped(self.index,item):
                self.instruction.configure(text="This item is outside the crop. Click the floor to move it back.")
            else:
                self.instruction.configure(text="Drag the item to reposition it.")
            self.paint()

    def change_weight(self):
        if self.selected is None:
            return
        items=self.entry()["items"]
        value=int(self.weight.get())
        if wall_object(items[self.selected]["model"]) and value<9:
            self.instruction.configure(text="Wall objects stay fixed.")
            self.refresh_items()
            return
        if value<9 and sum(i["weight"]<9 for n,i in enumerate(items) if n!=self.selected)>=MAX_MOVABLE:
            messagebox.showerror("Weight",f"A room can have up to {MAX_MOVABLE} movable items.")
            self.refresh_items()
            return
        self.remember()
        items[self.selected]["weight"]=value
        if value<9:
            for i,axis in enumerate(("x","y")):
                items[self.selected][axis]=snap(self.index,items[self.selected][axis],i)
        self.refresh()

    def rotate_item(self):
        if self.selected is not None:
            item=self.entry()["items"][self.selected]
            rotation=(item["rotation"]+1)%4
            if item["model"] not in MODELS and not model_sprite(item["model"],rotation).getbbox():
                self.instruction.configure(text="Draw the next view in Pixel artwork before rotating.")
                return
            self.remember()
            item["rotation"]=rotation
            self.refresh()

    def delete_item(self):
        if self.selected is not None:
            self.remember()
            del self.entry()["items"][self.selected]
            self.selected=None
            self.refresh()

    def change_field(self,key):
        value=self.fields[key].get().strip()
        if not value or value==self.entry()[key]:
            return
        if key=="name" and (len(value)>34 or any(r["name"]==value for r in self.design["rooms"])):
            messagebox.showerror("Room name","Use a unique name of at most 34 characters.")
            self.fields[key].set(self.entry()[key])
            return
        self.remember()
        self.entry()[key]=value
        self.refresh()

    def change_dimensions(self):
        size=[int(value.get()) for value in self.grid_fields]
        if size!=list(rooms.dimensions(self.index)):
            placements=[self.entry().get("ammo"),*(actor.get("tile") for actor in self.entry().get("actors",()))]
            if any(tile is not None and any(coord>=count for coord,count in zip(tile,size)) for tile in placements):
                for value,count in zip(self.grid_fields,rooms.dimensions(self.index)):
                    value.set(str(count))
                self.instruction.configure(text="Move the ammo or character spawn before shrinking the floor.")
                return
            self.remember()
            self.entry()["size"]=size
            self.refresh()
            hidden=sum(cropped(self.index,item) for item in self.entry()["items"])
            self.instruction.configure(text=f"Room cropped. {hidden} items outside the new floor." if hidden
                                       else "Room resized at the same tile scale.")

    def add_room(self):
        if len(self.design["rooms"])>=rooms.MAX_ROOMS:
            messagebox.showerror("Room limit",f"The game can hold up to {rooms.MAX_ROOMS} rooms.")
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("Add a room")
        dialog.transient(self.root)
        dialog.grab_set()
        panel = ttk.Frame(dialog,padding=14)
        panel.pack(fill="both",expand=True)
        fields = {}
        for row,(key,label,choices) in enumerate((("name","Room name",None),("district","District",rooms.SCENES),
                                                  ("floor","Floor design",FLOORS),("wall","Wall design",tuple(WALLS)),
                                                  ("cols","X tiles",rooms.DIMENSIONS),("rows","Y tiles",rooms.DIMENSIONS))):
            fields[key] = tk.StringVar(value="" if key=="name" else "9" if key in ("cols","rows") else self.entry()[key])
            ttk.Label(panel,text=label).grid(row=row,column=0,sticky="w",padx=(0,6),pady=4)
            if choices:
                widget = ttk.Combobox(panel,textvariable=fields[key],width=29,values=choices,state="readonly")
            else:
                widget = ttk.Entry(panel,textvariable=fields[key],width=31)
                widget.focus_set()
            widget.grid(row=row,column=1,sticky="ew",pady=4)

        def create():
            values = {key:field.get().strip() for key,field in fields.items()}
            name = values["name"]
            if not name or len(name)>34 or any(row["name"]==name for row in self.design["rooms"]):
                messagebox.showerror("Room name","Use a unique name of 1 to 34 characters.",parent=dialog)
                return
            self.remember()
            id_ = max(100,max(row["id"] for row in self.design["rooms"])+1)
            size=[int(values.pop("cols")),int(values.pop("rows"))]
            self.design["rooms"].append({**values,"id":id_,"size":size,"variant":0,
                                          "doors":[None]*4,"door_options":[{} for _ in range(4)],"items":[]})
            dialog.destroy()
            self.select_room(id_)

        ttk.Button(panel,text="Add room",command=create).grid(row=6,column=1,sticky="e",pady=(8,0))
        ttk.Button(panel,text="Cancel",command=dialog.destroy).grid(row=6,column=0,sticky="w",pady=(8,0))
        dialog.bind("<Return>",lambda _:create())

    def delete_room(self):
        case=self.design.get("case")
        protected=rooms.PROTECTED
        if case:
            protected={0,case["exchange_room"],case["baggage_room"],case["building_access"]["room"],
                       *(event["room"] for event in case.get("events",[]))}
            if case.get("fire"):
                protected.add(case["fire"]["room"])
        if self.active in protected or ("case" in self.design and any(
                clue["room"]==self.active and clue["required"] for clue in self.design["clues"])):
            messagebox.showinfo("Story room","This room is required by the case and can be edited.")
            return
        if not messagebox.askyesno("Remove room",f'Remove "{self.entry()["name"]}" and its doors?'):
            return
        self.remember()
        dead=self.active
        self.design["rooms"]=[r for r in self.design["rooms"] if r["id"]!=dead]
        for clue in self.design["clues"]:
            if clue["room"]==dead:
                clue.update(room=None,tile=None)
        for row in self.design["rooms"]:
            row["doors"]=[None if target==dead else target for target in row["doors"]]
        self.select_room(0)

    def link_dialog(self,direction):
        win=tk.Toplevel(self.root)
        win.transient(self.root)
        win.title(f"{DIRECTIONS[direction]} exit")
        win.grab_set()
        rows={r["name"]:r for r in self.design["rooms"] if r["id"]!=self.active}
        existing=self.entry()["doors"][direction]
        initial=next((r["name"] for r in rows.values() if r["id"]==existing),"")
        value=tk.StringVar(value=initial)
        ttk.Label(win,text=f"Connect {self.entry()['name']} to a room").pack(padx=12,pady=8)
        choices=ttk.Combobox(win,textvariable=value,values=sorted(rows),width=36)
        choices.pack(padx=12,pady=4)
        options = rooms.door_option(self.index,direction)
        appearance = tk.StringVar(value=options.get("style","Auto"))
        width = tk.StringVar(value=str(options.get("width",len(rooms.exit_span(self.index,direction)) or 2)))
        stones = tk.StringVar(value=options.get("stone_size","Medium"))
        settings=ttk.Frame(win)
        settings.pack(fill="x",padx=12,pady=6)
        for row,(key,var,values) in enumerate((
            ("Style",appearance,rooms.DOOR_STYLES),
            ("Opening width (tiles)",width,tuple(range(1,rooms.GRID_STRIDE+1))),
            ("Cobblestone size",stones,("Small","Medium","Large")),
        )):
            ttk.Label(settings,text=key).grid(row=row,column=0,sticky="w",padx=(0,8),pady=2)
            ttk.Combobox(settings,textvariable=var,values=values,state="readonly",width=18).grid(
                row=row,column=1,sticky="ew",pady=2)
        ttk.Label(win,text="Width applies to both rooms. Style applies to this side.").pack(anchor="w",padx=12)

        actions=ttk.Frame(win)
        actions.pack(padx=12,pady=10)

        def apply(remove=False):
            name=value.get()
            if not remove and name not in rows:
                messagebox.showerror("Choose a room","Select or type an existing room name.",parent=win)
                return
            target=None if remove else rows[name]
            if target and target["doors"][direction^1] not in (None,self.active):
                messagebox.showerror("Door occupied","The opposite side already has a door.",parent=win)
                return
            if target:
                axis=1 if direction<2 else 0
                target_size=target.get("size",[11,11] if target["id"]==0 else [9,9])
                maximum=min(rooms.dimensions(self.index)[axis],target_size[axis])
                if int(width.get())>maximum:
                    messagebox.showerror("Opening too wide",f"These rooms support up to {maximum} tiles on this edge.",parent=win)
                    return
                if "case" in self.design:
                    trial=copy.deepcopy(self.design["rooms"])
                    by_id={row["id"]:row for row in trial}
                    if existing is not None:
                        by_id[existing]["doors"][direction^1]=None
                    by_id[self.active]["doors"][direction]=target["id"]
                    by_id[target["id"]]["doors"][direction^1]=self.active
                    try:
                        rooms.door_grid(trial)
                    except ValueError as error:
                        messagebox.showerror("Door conflicts with the room grid",str(error),parent=win)
                        return
            self.remember()
            if existing is not None:
                next(r for r in rows.values() if r["id"]==existing)["doors"][direction^1]=None
            self.entry()["doors"][direction]=None if remove else target["id"]
            source_options=self.entry().setdefault("door_options",[{} for _ in range(4)])
            source_options[direction]={}
            if target:
                target["doors"][direction^1]=self.active
                source_options[direction]={"style":appearance.get(),"width":int(width.get()),"stone_size":stones.get()}
                target_options=target.setdefault("door_options",[{} for _ in range(4)])
                target_options[direction^1]["width"]=int(width.get())
            win.destroy()
            self.refresh()

        ttk.Button(actions,text="Save exit",command=apply).pack(side="left")
        ttk.Button(actions,text="Remove door",command=lambda:apply(True)).pack(side="left",padx=5)
        ttk.Button(actions,text="Cancel",command=win.destroy).pack(side="left")
        choices.focus_set()

    def refresh_graph(self,force=False):
        if not force and not self.graph_needs_refresh:
            return
        self.graph_needs_refresh=False
        entries={row["id"]:row for row in self.design["rooms"]}
        levels={}
        distance={}
        origin=0
        while len(distance)<len(entries):
            distance[origin]=max(distance.values(),default=-2)+2
            todo=[origin]
            for room in todo:
                for n in entries[room]["doors"]:
                    if n is not None and n not in distance:
                        distance[n]=distance[room]+1
                        todo.append(n)
            origin=next((r for r in entries if r not in distance),None)
        for room,depth in distance.items():
            levels.setdefault(depth,[]).append(room)
        try:
            grid=rooms.door_grid(entries.values())
        except ValueError:
            grid={room:(depth,k) for depth,column in levels.items() for k,room in enumerate(column)}
        self.nodes={room:((25+x*192)*self.zoom,(28+y*61)*self.zoom)
                    for room,(x,y) in grid.items()}
        self.graph.delete("all")
        for room,(x,y) in self.nodes.items():
            for direction,target in enumerate(entries[room]["doors"]):
                if target is None or target<room:
                    continue
                nx,ny=self.nodes[target]
                self.graph.create_line(x+57*self.zoom,y,nx+57*self.zoom,ny,
                                       fill=("#8dbcae","#8dbcae","#c5a267","#c5a267")[direction],width=2)
        for room,(x,y) in self.nodes.items():
            tag=f"r{room}"
            self.graph.create_rectangle(x,y-13*self.zoom,x+166*self.zoom,y+13*self.zoom,
                                       fill="#71583d" if room==self.active else "#29394b",outline="#a89570",tags=(tag,))
            label=entries[room]["name"]
            self.graph.create_text(x+6*self.zoom,y,text=label if len(label)<=26 else label[:24]+"…",
                                  anchor="w",font=("TkDefaultFont",max(5,round(8*self.zoom))),fill="#f4e6c6",tags=(tag,))
            self.graph.tag_bind(tag,"<Double-1>",lambda e,r=room:self.open_from_graph(r))
        self.graph.configure(scrollregion=self.graph.bbox("all"))

    def open_from_graph(self,id_):
        self.select_room(id_)
        self.tabs.select(0)

    def rescale(self,factor):
        self.zoom=max(.28,min(1.6,self.zoom*factor))
        self.refresh_graph(True)

    def find_active(self):
        self.refresh_graph(True)
        x,y=self.nodes[self.active]
        left,top,right,bottom=self.graph.bbox("all")
        self.graph.xview_moveto(max(0,(x-left-80)/max(1,right-left)))
        self.graph.yview_moveto(max(0,(y-top-50)/max(1,bottom-top)))

    def undo(self):
        if self.history:
            self.design,self.active=self.history.pop()
            self.selected=None
            self.dirty=True
            self.graph_needs_refresh=True
            self.refresh()
            self.repaint_pixel_art()
            if self.tabs.index("current")==1:self.refresh_graph()

    def save(self,as_new=False):
        dest=filedialog.asksaveasfilename(defaultextension=".json",initialdir=self.path.parent,
                                         initialfile=self.path.name,filetypes=[("Room design","*.json")]) if as_new else str(self.path)
        if not dest:
            return False
        self.apply_art()
        try:
            self.sync()
            self.path=Path(dest).resolve()
            with tempfile.NamedTemporaryFile("w",dir=self.path.parent,delete=False,encoding="utf-8") as f:
                json.dump(self.design,f,indent=2,ensure_ascii=False)
                f.write("\n")
            os.replace(f.name,self.path)
        except (OSError,ValueError,KeyError) as e:
            messagebox.showerror("Save failed",str(e))
            return False
        self.dirty=False
        self.refresh()
        return True

    def open(self):
        if not self.confirm_changes():
            return
        choice=filedialog.askopenfilename(initialdir=self.path.parent,filetypes=[("Room design","*.json")])
        if not choice:
            return
        try:
            design=json.loads(Path(choice).read_text())
            for row in design["rooms"]:
                if row["floor"] not in FLOORS or row["wall"] not in WALLS:
                    raise ValueError(f'Unknown room style in {row["name"]}.')
                names=set(MODELS)|set(design.get("art",{}).get("models",{}))
                if any(p["model"] not in names or not 1<=p["weight"]<=9 for p in row["items"]):
                    raise ValueError(f'Unknown item or weight in {row["name"]}.')
            rooms.apply_design(design)
        except (OSError,ValueError,KeyError,TypeError) as e:
            messagebox.showerror("Open failed",str(e))
            return
        self.design,self.path=design,Path(choice)
        if hasattr(self,"pixel_editor") and self.pixel_editor.window.winfo_exists():
            self.pixel_editor.window.destroy()
        self.clue_id=0
        self.dirty=False
        self.history.clear()
        self.graph_needs_refresh=True
        self.select_room(0)
        thumbnail.cache_clear()
        self.refresh_catalogue()

    def apply_art(self):
        if hasattr(self,"pixel_editor") and self.pixel_editor.window.winfo_exists():
            self.pixel_editor.apply()

    def confirm_changes(self):
        self.apply_art()
        if not self.dirty:
            return True
        result=messagebox.askyesnocancel("Unsaved design","Save your changes?")
        return result is not None and (not result or self.save())

    def close(self):
        if self.confirm_changes():
            self.root.destroy()

    def validate(self):
        from pushables import validate_design
        try:
            self.apply_art()
            self.sync()
            validate_design()
        except (ValueError,KeyError) as e:
            messagebox.showerror("Design needs changes",str(e))
            return False
        messagebox.showinfo("Design ready","Every room and story tile is reachable.")
        return True

    def build(self):
        if not self.validate() or not self.save():
            return
        project=DESIGN_PATH.parent
        assembler=shutil.which("sjasmplus") or "/tmp/movie-sjasmplus/sjasmplus"
        if not Path(assembler).is_file():
            messagebox.showerror("Assembler missing","Install sjasmplus and put it on PATH.")
            return
        dlg=tk.Toplevel(self.root)
        dlg.title("Building L.A. PI Story")
        output=tk.Text(dlg,height=18,width=88)
        output.pack(fill="both",expand=True)
        log=tempfile.TemporaryFile("w+b")
        process=subprocess.Popen(["make","DESIGN="+str(self.path),"SJASMPLUS="+assembler],
                                 cwd=project,stdout=log,stderr=subprocess.STDOUT)
        output.insert("end","Building the game and ROOMS.DAT…\n")
        def poll():
            if process.poll() is None:
                self.root.after(300,poll)
                return
            log.seek(0)
            details=log.read().decode(errors="replace")
            log.close()
            if output.winfo_exists():
                output.insert("end",details)
                output.insert("end","\nBuild complete.\n" if process.returncode==0 else "\nBuild failed.\n")
                output.see("end")
        poll()


def main():
    root=tk.Tk()
    try:
        Editor(root,sys.argv[1] if len(sys.argv)>1 else DESIGN_PATH)
    except (OSError,ValueError,TypeError,KeyError) as error:
        root.withdraw()
        messagebox.showerror("Cannot open room design",str(error))
        root.destroy()
        return 1
    root.mainloop()
    return 0


if __name__=="__main__":
    raise SystemExit(main())
