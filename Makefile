PYTHON ?= python3
SJASMPLUS ?= sjasmplus
DESIGN ?= falcon-design.json

.PHONY: all
all: LA-PI-Story.nex ROOMS.DAT

.PHONY: check-design
check-design:

build/.design-config: check-design
	mkdir -p build
	@$(PYTHON) -c 'from pathlib import Path; from hashlib import sha256; import sys; src=Path(sys.argv[1]); out=Path("build/.design-config"); key=str(src.resolve())+"\n"+sha256(src.read_bytes()).hexdigest()+"\n"; out.write_text(key) if not out.exists() or out.read_text()!=key else None' "$(DESIGN)"

build/.art: build/.design-config art.py investigation.py evidence.py typography.py sound.py title-poster.png detective-turns.png action-turns.png cast-turns.png $(wildcard fonts/*.ttf) design.py pushables.py rooms.py scenes.py venues.py cast.py motion.py sets.py office.py wide.py guidance.py detective.py pixel_assets.py detective-sheet.png cast-sheet.png office-art.png atlas/Map1.png atlas/Map2.png atlas/Map3.png
	LAPI_DESIGN="$(DESIGN)" $(PYTHON) art.py
	touch $@

ROOMS.DAT: build/.art
	cp build/ROOMS.DAT build/ROOMS.NEW
	mv build/ROOMS.NEW $@

LA-PI-Story.nex: game.asm actors.asm case.asm pursuit.asm pushables.asm sound.asm room_ui.asm build/.art
	$(SJASMPLUS) --sym=build/game.sym game.asm


.PHONY: editor
editor: room-editor

room-editor: room-editor.c
	$(CC) -o $@ $< $$(python3-config --embed --cflags --ldflags)
