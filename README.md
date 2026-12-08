# L.A. PI Story

An isometric mystery for the ZX Spectrum Next. The default build adapts
`The_Maltese_Falcon_Game_Design.pdf` as a 14-chapter case. Play Sam Spade and
explore 100 rooms across 15 districts of fictionalized 1928 San Francisco.
The earlier Nora and Voss case remains in `room-design.json`.

## Play

Put **both** `LA-PI-Story.nex` and `ROOMS.DAT` in the same folder on your Next
SD card. Open the NEX from the NextZXOS Browser. The build targets core 3.1.0
or later. The game uses native 320×256 Layer 2 with 256 indexed colors. Room artwork loads from the data file when you cross a threshold.

In JNEXT, keep the two files side by side and open the NEX as a Next program.
Run `./play-jnext` from this directory to use direct loading with save writes
enabled. Set `JNEXT` to the emulator's path if it is installed outside your PATH.

| Action | Default key | Kempston port 1 |
|---|---|---|
| Move northeast / southwest | Q / A | Up / Down |
| Move northwest / southeast | O / P | Left / Right |
| Move north / south | Q+O / A+P | Up+Left / Down+Right |
| Move west / east | A+O / Q+P | Down+Left / Up+Right |
| Pick up, interact, punch, or fire | Space | Fire |
| Open or close the atlas | M | |
| Turn atlas or case-file pages | O / P | Left / Right |
| Open or close the notebook | C | |
| Talk or consult Effie | T | |
| Use evidence, retrieve the parcel, or make the final choice | E | |
| Save the case / load a saved case | S / L | |
| Redefine movement and Action | 0 | |

Walk through the doorways to travel. At an illustrated clue, use Action to
inspect it or T to speak. E can present or use evidence where the story calls
for it. The agency's pistol remains beside the side table.

Open the notebook with **C**. Move the cursor with Q/A, turn pages with O/P,
select or deselect filed clues with Space, and press **Enter** to compare
them. The notebook shows evidence, deduction, and chapter progress. Use
Enter on a confirmed deduction to review its result and next lead. Use
M to see the room grid, your current room, and its exits.
While in a room, press **S** to write `FALCON.SAV` beside `ROOMS.DAT`.
Press **L** in a room or at the title to restore it. Keep `FALCON.SAV` when
replacing the game files. Manual JNEXT direct loads need
`--esxdos-stub-writable` for saving.

Space gives clues and pickups priority at their markers. In combat it
punches a nearby felon or fires at range once you have the pistol. The
pistol holds six rounds. Use Space on an ammo box to refill it. Felons
wind up before hitting or firing. Furniture blocks line of sight. The five
HP pips show your health. A knockout returns you to the office with your
evidence and equipment.

Custom key bindings last until reload. 0, C, and M are reserved.

## Artwork and build

All 100 rooms are assembled from room geometry and furniture. The detective,
furniture, and doorways use the same floor projection. Each rotatable
furniture model supplies its drawing, silhouette, and floor bounds. A room
layout checks the whole length of each walking step against those bounds.
Foreground pixels use the projected near edge of the model to hide covered
parts of the detective. The office starts at 11×11 tiles and other rooms start at 9×9. X and Y
can each be set from 5 to 11 tiles.

The detective has eight walking directions, including straight front, back,
and side views, plus punch and firing poses. The supporting
cast comes from an eight-figure sprite sheet of period characters. The game
build creates patrols on accessible tiles, preserving routes to exits and
clue interactions. A standard detective step takes thirteen game updates,
and a supporting character takes about twenty-six. Six of the thirty cast appearances
are male felons with punch and firing poses.

With Python 3, Pillow 10.1 or later, and SjASMPlus, run `make`. Use
`make SJASMPLUS=/path/to/sjasmplus` if needed. The `atlas/` folder holds the
map artwork used by the earlier Nora and Voss case.
`rooms.py` defines the itinerary and clues. `office.py` defines shared
projection and furniture placement, as well as the first three room layouts.
`venues.py` provides the rest of the room layouts and furniture, and
`cast.py` places and draws the supporting characters. The game loads the
resulting backgrounds, palettes, depth and walking data from `ROOMS.DAT`.


## Linux Room Editor

Run `python3 room_editor.py falcon-design.json` or `./room-editor falcon-design.json`
from this directory. The bundled launcher was built for x86-64 Linux. To
rebuild the launcher, run `make -B editor` with a C compiler and Python
development headers. The editor needs Python, Tk, and Pillow. Building the
game also needs SjASMPlus.

For desktop integration, install the launcher and its project files together,
make `room-editor` available on your PATH, and install `room-editor.svg` under
the icon name `room-editor`. Then use the included **Room Editor.desktop** file.

- Select a room or find it by name. **Add room** opens the wall, floor and
  district and X/Y tile choices. Edit those choices later in the Room tab.
  Resizing trims or extends the floor and walls at a fixed tile size.
  Furniture beyond the new edge stays in the design, marked **outside crop**.
  Select it and click the floor to bring it back into the room.
- The four **Doors** buttons connect or disconnect the two sides of a
  doorway. Each exit has a style and a width. Width applies to both ends;
  style and cobblestone size are set separately on each side. **Auto** picks
  cobblestones for open streets and board ends for piers. Normal doors
  show a partly closed leaf at rear exits up to two tiles wide. Wider
  openings show the floor fading toward the adjacent room. Use
  **Connections** to inspect the graph and double-click a room to open it.
- Select a model to preview it, **Rotate preview**, then **Place in room**
  to add it at an open spot. Drag an item to move it, or select it and use
  **Rotate item**. The **Weight** control runs from 1 (lightest) to 9
  (fixed). Each room supports two movable items, with 8 KiB total for
  their artwork. Movable items snap to the walking grid.
- Open **Clues** to select one of the 66 illustrated entries. Edit its name,
  case note, artwork, lock, and whether it is required. Choose a room and tile
  or use **Place on floor…** and click the room preview. Each room can hold
  one clue. Use **Unplaced** to take an optional clue off the map.
- **Open design**, **Save**, and **Save as** work with editable JSON maps.
  Use **Validate** to find blocked doors, inaccessible story positions,
  or disconnected rooms. Story rooms can be edited. Their identities
  are required by the case.
- **Characters** adds, edits, and removes up to two characters per room.
  Choose their chapter range and behaviour, then use **Place on floor** for
  an exact spawn tile or **Auto spawn** to let the game pick a safe spot.
  **New character** adds a named character using one of the existing sprites.
- **Case** edits chapters, recipes, people, events, endings, and access rules.
  Use **Clues** to edit a lead's location, graphic, category and interaction.
- **Pixel artwork** opens an editor for objects, wall objects, room surfaces,
  the HUD, screen artwork, clue icons, and character poses. Objects have four
  editable views. Create an object, draw its views, then use **Place** to put
  it in the current room. Use **Choose colour** for a new colour or
  **Eyedropper** to sample the canvas. The **Zoom** controls and Ctrl plus
  mouse wheel change magnification. With **Select**, drag to mark a rectangle,
  then drag inside it to move its pixels. Press Esc to clear the selection.
  Remove placed objects from the Room tab.
  Save the design to keep artwork changes before building.
- Set the collision width and depth when creating a new object. For an
  existing object, use **Collision size…** in Pixel artwork or select it
  in the Room tab and use the same button. Changes apply to every placement
  of the model. The gold outline shows the footprint in the Room tab and
  in Pixel artwork. Use **Show collision** beside **Collision size…** to
  toggle that overlay. The **Isometric grid** has its own toggle.
- Choose **House exterior wall** in the Room tab's **Walls** menu for dark
  brickwork that continues above the visible room.
- Use **Place ammo** in the Room tab and click a free tile to add a six-round
  refill. **Remove ammo** clears it.
- **Build game** compiles the current design. From a terminal, use
  `make DESIGN="/path/to/My Design.json"` for a saved case, `make` for
  `falcon-design.json`, or `make DESIGN=room-design.json` for the earlier case.
  A design supports up to 128 rooms.
  Copy the resulting **LA-PI-Story.nex** and **ROOMS.DAT** together.

In the game, keep walking into a movable item to push it. Light items
repeat faster than heavy ones. The detective stops when the item reaches
a wall, another obstacle, or a space needed to keep the case reachable.
Item positions persist while you travel between rooms and reset with a
new case.
