"""Room-level cast placement controls for the map editor."""
from copy import deepcopy
import tkinter as tk
from tkinter import messagebox, ttk

from cast import FIGURES
from investigation import MAX_ROOM_ACTORS


class RoomCastEditor(ttk.Frame):
    behaviours={
        'Patrol':(False,False,True),
        'Stay put':(False,False,False),
        'Hostile patrol':(True,False,True),
        'Hostile guard':(True,False,False),
        'Pursue Spade':(True,True,True),
    }

    def __init__(self,parent,editor):
        super().__init__(parent,padding=8)
        self.editor=editor
        self.room=None
        self.selected=None
        self.people={}
        self.person=tk.StringVar()
        self.first=tk.StringVar()
        self.last=tk.StringVar()
        self.behaviour=tk.StringVar(value='Patrol')
        self.title=tk.StringVar()
        ttk.Label(self,textvariable=self.title).pack(anchor='w',pady=(0,5))
        self.list=ttk.Treeview(self,columns=('character','behaviour','chapters','spawn'),show='headings',height=4)
        for column,label,width in (('character','Character',160),('behaviour','Behaviour',105),
                                   ('chapters','Chapters',70),('spawn','Spawn tile',90)):
            self.list.heading(column,text=label)
            self.list.column(column,width=width)
        self.list.pack(fill='x')
        self.list.bind('<<TreeviewSelect>>',self.pick)
        form=ttk.Frame(self); form.pack(fill='x',pady=8)
        controls=[]
        for index,(label,variable,values,width) in enumerate((
                ('Character',self.person,(),25),('Behaviour',self.behaviour,tuple(self.behaviours),17),
                ('From chapter',self.first,(),5),('Through chapter',self.last,(),5))):
            row,pair=divmod(index,2)
            column=pair*2
            ttk.Label(form,text=label).grid(row=row,column=column,sticky='w',padx=(4,2),pady=2)
            field=ttk.Combobox(form,textvariable=variable,values=values,state='readonly',width=width)
            field.grid(row=row,column=column+1,sticky='w',padx=(0,8),pady=2)
            controls.append(field)
        self.person_box,_,self.first_box,self.last_box=controls
        buttons=ttk.Frame(self); buttons.pack(fill='x')
        self.buttons={}
        for text,command in (('Add',self.add),('Update',self.update_actor),('Remove',self.remove),
                             ('Place on floor',self.place),('Auto spawn',self.auto_spawn),('New character…',self.new_person)):
            button=ttk.Button(buttons,text=text,command=command)
            button.pack(side='left',padx=(0,4))
            self.buttons[text]=button

    def refresh(self):
        row=self.editor.entry()
        if row['id']!=self.room:
            self.selected=None
            self.room=row['id']
        case=self.editor.design.get('case')
        if case is None:
            self.title.set('Open a case design to place characters.')
            for button in self.buttons.values():button.state(['disabled'])
            self.list.delete(*self.list.get_children())
            return
        actors=row.get('actors',[])
        self.title.set(f'{row["name"]} · {len(actors)}/{MAX_ROOM_ACTORS} character slots')
        self.people={f'{person["name"]} [{key}]':key for key,person in case['people'].items()}
        self.person_box.configure(values=tuple(sorted(self.people)))
        if self.person.get() not in self.people:
            self.person.set(next(iter(sorted(self.people)),''))
        chapters=tuple(range(row.get('chapter',1),len(case['chapters'])+1))
        for box,var,default in ((self.first_box,self.first,chapters[0]),(self.last_box,self.last,chapters[-1])):
            box.configure(values=chapters)
            if var.get() not in tuple(map(str,chapters)):
                var.set(str(default))
        self.list.delete(*self.list.get_children())
        labels={state:name for name,state in self.behaviours.items()}
        for i,actor in enumerate(actors):
            state=(actor['hostile'],actor['pursue'],actor.get('patrol',True))
            tile=actor.get('tile')
            self.list.insert('', 'end',iid=str(i),values=(case['people'][actor['person']]['name'],
                labels.get(state,'Pursue Spade'),f'{actor["chapter"]}–{actor["until"]}',
                'Automatic' if tile is None else f'{tile[0]}, {tile[1]}'))
        if self.selected is not None and self.selected<len(actors):
            self.list.selection_set(str(self.selected))
            self.load_actor(actors[self.selected],labels)
        else:
            self.selected=None
        self.buttons['Add'].state(['disabled' if len(actors)>=MAX_ROOM_ACTORS else '!disabled'])
        self.buttons['New character…'].state(['!disabled'])
        for key in ('Update','Remove','Place on floor','Auto spawn'):
            self.buttons[key].state(['disabled' if self.selected is None else '!disabled'])

    def load_actor(self,actor,labels):
        self.person.set(next(label for label,key in self.people.items() if key==actor['person']))
        self.first.set(str(actor['chapter']))
        self.last.set(str(actor['until']))
        state=(actor['hostile'],actor['pursue'],actor.get('patrol',True))
        self.behaviour.set(labels.get(state,'Pursue Spade'))

    def pick(self,_):
        chosen=self.list.selection()
        if chosen and int(chosen[0])!=self.selected:
            self.selected=int(chosen[0])
            labels={state:name for name,state in self.behaviours.items()}
            self.load_actor(self.editor.entry()['actors'][self.selected],labels)
            for key in ('Update','Remove','Place on floor','Auto spawn'):
                self.buttons[key].state(['!disabled'])

    def change(self,fn):
        actors=deepcopy(self.editor.entry().get('actors',[]))
        try:
            fn(actors)
            self.editor.set_cast(actors)
        except (KeyError,ValueError) as error:
            messagebox.showerror('Character placement',str(error),parent=self)
            return False
        return True

    def properties(self):
        hostile,pursue,patrol=self.behaviours[self.behaviour.get()]
        person=self.people[self.person.get()]
        return dict(person=person, chapter=int(self.first.get()), until=int(self.last.get()),
                    hostile=hostile,pursue=pursue,patrol=patrol)

    def add(self):
        index=len(self.editor.entry().get('actors',[]))
        if self.change(lambda actors:actors.append(self.properties())):
            self.selected=index
            self.refresh()

    def update_actor(self):
        if self.selected is not None:
            self.change(lambda actors:actors[self.selected].update(self.properties()))

    def remove(self):
        if self.selected is not None:
            self.change(lambda actors:actors.pop(self.selected))

    def place(self):
        if self.selected is not None:
            self.editor.place_actor(self.selected)

    def auto_spawn(self):
        if self.selected is not None:
            self.change(lambda actors:actors[self.selected].pop('tile',None))

    def new_person(self):
        win=tk.Toplevel(self)
        win.title('New character')
        win.transient(self.winfo_toplevel())
        win.grab_set()
        name=tk.StringVar()
        sprite=tk.StringVar(value=FIGURES[0])
        ttk.Label(win,text='Name').grid(row=0,column=0,padx=6,pady=6)
        entry=ttk.Entry(win,textvariable=name,width=30)
        entry.grid(row=0,column=1,padx=6,pady=6)
        ttk.Label(win,text='Sprite').grid(row=1,column=0,padx=6,pady=6)
        ttk.Combobox(win,textvariable=sprite,values=FIGURES,state='readonly').grid(row=1,column=1,padx=6,pady=6)
        def create():
            value=name.get().strip()
            if not 1<=len(value)<=40:
                messagebox.showerror('New character','Enter a name up to 40 characters.',parent=win)
                return
            people=self.editor.design['case']['people']
            key=next(f'extra_{i}' for i in range(1,len(people)+2) if f'extra_{i}' not in people)
            self.editor.remember()
            people[key]={'name':value,'sprite':sprite.get()}
            self.selected=None
            self.editor.refresh()
            if self.list.selection():self.list.selection_remove(*self.list.selection())
            self.person.set(f'{value} [{key}]')
            win.destroy()
        ttk.Button(win,text='Create character',command=create).grid(row=2,column=1,padx=6,pady=6)
        entry.focus_set()
