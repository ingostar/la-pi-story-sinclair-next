; Case rules and player-facing investigation tools.
init_case:
    ld a,1
    ld (chapter),a
    xor a
    ld (baggage_retrieved),a
    ld (case_keys_held),a
    ld (combine_feedback),a
    ld hl,deduction_flags
    ld (hl),a
    ld (deduction_flags+1),a
    ld (deduction_flags+2),a
    ld (deduction_flags+3),a
    ld (event_flags),a
    ld (event_flags+1),a
    ret

; Carry when the clue or witness is not in its scheduled chapter.
clue_active:
    ld hl,chapter_clues
    add hl,a
    ld a,(chapter)
    cp (hl)
    ret

case_actor_active:
    ld b,a
    and 15
    inc a
    ld c,a
    ld a,(chapter)
    cp c
    ret c
    ld a,b
    swapnib
    and 15
    inc a
    ld hl,chapter
    cp (hl)
    ret

case_door:
    ld hl,chapter_rooms
    add hl,a
    ld a,(chapter)
    cp (hl)
    jr c,.locked
    ld a,c
    cp FIRE_ROOM
    jr nz,.ordinary
    ld a,(chapter)
    cp FIRE_BEGIN
    jr c,.ordinary
    cp FIRE_END
    jr nc,.ordinary
    ld a,18
    jr .notice
.ordinary:
    ld a,c
    cp RECEPTION_ROOM
    jr z,.verify
    or a
    ret
.verify:
    ld de,reception_evidence
.scan:
    ld a,(de)
    cp 255
    jr z,.receipt
    call clue_check
    ret nz
    inc de
    jr .scan
.receipt:
    ld a,10
    jr .notice
.locked:
    ld a,11
.notice:
    call set_notice
    scf
    ret

case_interact:
    ld a,(room)
    cp EXCHANGE_ROOM
    jr nz,.clue
    ld a,(chapter)
    cp CHAPTER_COUNT
    jr nz,.clue
    ld a,(room_evidence_tile)
    cp c
    jp z,case_choices
.clue:
    ld a,(room_evidence_tile)
    cp c
    jr nz,.elsewhere
    ld a,(room_evidence)
    cp CLUE_COUNT
    jr nc,.elsewhere
    call clue_active
    jr c,.locked
    ld a,(room_evidence)
    call clue_check
    jr nz,.review
    ld a,(room_evidence)
    cp SHOW_TARGET
    jr nz,.baggage
    ld a,SHOW_EVIDENCE
    call clue_check
    jr nz,.baggage
    ld a,17
    jp set_notice
.baggage:
    ld a,(room)
    cp BAGGAGE_ROOM
    jr nz,.exchange
    ld a,PARCEL_CLUE
    call clue_check
    jr z,.missing
    jp interact.collect
.exchange:
    cp EXCHANGE_ROOM
    jp nz,interact.collect
    ld a,(baggage_retrieved)
    or a
    jp nz,interact.collect
.missing:
    ld a,13
    jp set_notice
.review:
    ld a,8
    jp set_notice
.locked:
    ld a,9
    jp set_notice
.elsewhere:
    jp player_combat

case_talk:
    call player_tile
    ld c,a
    ld a,(room)
    cp 1
    jr nz,.clue
    ld a,(room_evidence_tile)
    cp c
    jr z,.clue
    ld a,16
    jp set_notice
.clue:
    ld a,(room_evidence_tile)
    cp c
    jp z,case_interact
    ld a,11
    jp set_notice

case_use:
    ld a,(room)
    cp BAGGAGE_ROOM
    jr nz,case_talk
    ld a,(chapter)
    cp CHAPTER_COUNT-1
    jr c,case_talk
    call player_tile
    ld hl,room_evidence_tile
    cp (hl)
    jr nz,case_talk
    ld a,BAGGAGE_CLUE
    call clue_check
    jr z,case_talk
    ld a,1
    ld (baggage_retrieved),a
    ld a,12
    jp set_notice

case_reserved_key:
    ld a,b
    cp $fb
    jr z,.talk_use
    cp $fd
    jr z,.save
    cp $bf
    jr z,.load_combine
    xor a
    ret
.talk_use:
    ld a,e
    and $14
    ret
.save:
    ld a,e
    and 2
    ret
.load_combine:
    ld a,e
    and 3
    ret

case_load_pressed:
    ld bc,$bffe
    in a,(c)
    cpl
    and 2
    ret

case_actions:
    ld bc,$bffe
    in a,(c)
    cpl
    and 2
    ld e,a
    ld b,$fd
    in a,(c)
    cpl
    and 2
    add a,a
    or e
    ld e,a
    ld b,$fb
    in a,(c)
    cpl
    and $14
    add a,a
    or e
    ld e,a
    ld a,(case_keys_held)
    cpl
    and e
    ld d,a
    ld a,e
    ld (case_keys_held),a
    ld a,d
    bit 1,a
    jp nz,case_load
    bit 2,a
    jp nz,case_save
    bit 3,a
    jp nz,case_use
    bit 5,a
    jp nz,case_talk
    ret

case_room_events:
    ld de,case_events
    ld c,0
.next:
    ld a,(de)
    cp 255
    ret z
    ld hl,room
    cp (hl)
    inc de
    jr nz,.skip
    ld a,(de)
    ld hl,chapter
    cp (hl)
    jr nz,.skip
    ld a,c
    ld hl,event_flags
    call flag_lookup
    jr nz,.skip
    ld a,(hl)
    or b
    ld (hl),a
    ld a,c
    add a,19
    ld (notice),a
    ret
.skip:
    inc de
    inc c
    jr .next

init_room_music:
    ld a,(room)
    ld hl,music_rooms
    add hl,a
    ld a,(hl)
    ld hl,ambient_active
    cp (hl)
    ret z
    ld (hl),a
    or a
    jr z,mute_room_music
    xor a
    ld (music_ticks),a
    ld hl,title_music
    ld (music_cursor),hl
    ret

tick_room_music:
    ld a,(ambient_active)
    or a
    ret z
    ld a,$fe
    call select_ay
    call tick_theme
    jr select_effects_ay
mute_room_music:
    xor a
    ld (ambient_active),a
    ld a,$fe
    call select_ay
    call mute_ay
select_effects_ay:
    ld a,$ff
    jp select_ay

draw_case_controls:
    ld de,case_controls_text
    call print_text
    ld a,(chapter)
    dec a
    ld hl,chapter_days
    add hl,a
    ld a,(hl)
    add a,'0'
    ld (day_text+4),a
    ld hl,239
    ld a,241
    call map_rect_start
    ld de,day_text
    jp print_text
case_controls_text: db "C Clues  M Map  Space Act",0
day_text: db "DAY 1",0

case_notebook:
    call mute_room_music
    xor a
    ld (case_page),a
    ld (case_row),a
    call clear_selection
.show:
    ld a,(case_page)
    add a,CASE_SCREEN
    call show_background
    ld e,3
    call notebook_marks
    ld d,$fa
    call notebook_cursor
    call notebook_feedback
.release:
    call wait_frame
    call notebook_requested
    jr nz,.release
    call enter_pressed
    jr nz,.release
    call read_controls
    or a
    jr nz,.release
.wait:
    call wait_frame
    call notebook_requested
    jp nz,.close
    call enter_pressed
    jp nz,.combine
    call read_controls
    bit 4,a
    jr nz,.toggle
    bit 0,a
    jr nz,.next_page
    bit 1,a
    jr nz,.prev_page
    bit 2,a
    jr nz,.down
    bit 3,a
    jr z,.wait
    ld a,(case_row)
    or a
    jr z,.release
    dec a
    jr .move_cursor
.down:
    ld a,(case_row)
    cp 7
    jr z,.release
    inc a
.move_cursor:
    push af
    ld d,0
    call notebook_cursor
    pop af
    ld (case_row),a
    ld d,$fa
    call notebook_cursor
    jp .release
.next_page:
    ld hl,case_page
    ld a,(hl)
    cp NOTEBOOK_PAGES-1
    jr z,.release
    inc (hl)
    jp .show
.prev_page:
    ld hl,case_page
    ld a,(hl)
    or a
    jr z,.release
    dec (hl)
    jp .show
.toggle:
    ld a,(case_page)
    cp CASE_PAGES
    jp nc,.release
    call selected_id
    cp CLUE_COUNT
    jp nc,.release
    call evidence_spent
    jp c,.release
    call selected_id
    call clue_check
    jp z,.release
    call selected_id
    call selection_check
    ld a,(hl)
    xor b
    ld (hl),a
    ld e,0
    call notebook_marks
    jp .release
.combine:
    ld a,(case_page)
    cp CASE_PAGES
    jr c,.match
    sub CASE_PAGES
    call selected_case_row
    cp DEDUCTION_COUNT
    jp nc,.release
    push af
    call deduction_check
    jr z,.unconfirmed
    pop af
    ld (last_deduction),a
    ld a,2
    ld (combine_feedback),a
    jr .feedback
.unconfirmed:
    pop af
    jp .release
.match:
    call match_deduction
.feedback:
    ld e,2
    call notebook_marks
    call clear_notebook_feedback
    call notebook_feedback
    jp .release
.close:
    ld a,1
    ld (action_held),a
.close_release:
    call wait_frame
    call notebook_requested
    jr nz,.close_release
    call show_room
    jp game_loop

enter_pressed:
    ld bc,$bffe
    in a,(c)
    cpl
    and 1
    ret

selected_id:
    ld a,(case_page)
selected_case_row:
    add a,a
    add a,a
    add a,a
    ld hl,case_row
    add a,(hl)
    ret

; E bit 0 masks unfiled entries. Bit 1 recolours newly spent evidence.
notebook_marks:
    ld a,(case_page)
    cp CASE_PAGES
    jr c,.evidence
    sub CASE_PAGES
    ld hl,deduction_flags
    add hl,a
    ld a,(hl)
    ld (filed_rows),a
    xor a
    ld (selected_rows),a
    jr .rows
.evidence:
    ld hl,clue_flags
    add hl,a
    ld a,(hl)
    ld (filed_rows),a
    ld a,(case_page)
    ld hl,selected_clues
    add hl,a
    ld a,(hl)
    ld (selected_rows),a
.rows:
    ld d,74
    ld b,8
.row:
    push bc
    push de
    ld hl,filed_rows
    srl (hl)
    jr nc,.unfiled
    ld a,(case_page)
    cp CASE_PAGES
    jr nc,.active
    push de
    add a,a
    add a,a
    add a,a
    add a,8
    sub b
    call evidence_spent
    pop de
    jr nc,.active
    bit 1,e
    jr z,.grey
    push de
    ld a,d
    call shade_spent_row
    pop de
.grey:
    ld a,d
    ld d,$92
    jr .fill
.active:
    ld hl,selected_rows
    bit 0,(hl)
    ld a,d
    ld d,$fa
    jr z,.fill
    ld d,$1c
.fill:
    ld hl,36
    ld bc,8*256+7
    call fill_rect
    jr .next
.unfiled:
    bit 0,e
    jr z,.next
    ld a,d
    sub 2
    ld d,0
    ld hl,50
    ld bc,245*256+13
    call fill_rect
.next:
    ld hl,selected_rows
    srl (hl)
    pop de
    pop bc
    ld a,d
    add a,17
    ld d,a
    djnz .row
    ret

; Carry when this clue belonged to at least one deduction, all solved.
evidence_spent:
    ld l,a
    ld h,0
    add hl,hl
    add hl,hl
    ld de,clue_deduction_masks
    add hl,de
    ex de,hl
    ld hl,deduction_flags
    ld bc,4*256
.mask:
    ld a,(de)
    or c
    ld c,a
    ld a,(hl)
    cpl
    ex de,hl
    and (hl)
    ret nz
    inc hl
    inc de
    ex de,hl
    djnz .mask
    ld a,c
    or a
    ret z
    scf
    ret

; The screen record holds a palette-index remap for the evidence lettering.
shade_spent_row:
    ld hl,36
    call map_rect_start
    ld a,(hl)
    cp $92
    ret z
    ld a,l
    sub 2
    ld hl,50
    call map_rect_start
    nextreg $56,ROOM_META
    ld d,$ce
    ld b,245
.column:
    push hl
    ld c,13
.pixel:
    ld e,(hl)
    ld a,(de)
    ld (hl),a
    inc l
    dec c
    jr nz,.pixel
    pop hl
    call next_rect_column
    djnz .column
    ret

; Draw the cursor, or erase it with the adjacent panel colour when D=0.
notebook_cursor:
    ld a,(case_row)
    ld e,a
    add a,a
    add a,a
    add a,a
    add a,a
    add a,e
    add a,74
    ld hl,26
    call map_rect_start
    ld a,d
    or a
    jr nz,.draw
    ld d,(hl)
.draw:
    ld a,l
    ld hl,27
    ld bc,5*256+7
    jp fill_rect

clear_notebook_feedback:
    ld hl,8
    ld a,233
    call map_rect_start
    ld d,(hl)
    push de
    ld hl,9
    ld a,233
    ld bc,151*256+22
    call fill_rect
    pop de
    ld hl,160
    ld a,233
    ld bc,151*256+22
    jp fill_rect

notebook_feedback:
    call notebook_progress
    nextreg $56,80
    ld a,(combine_feedback)
    cp 3
    jr nz,.status
    ld hl,12
    ld a,1
    call map_rect_start
    ld de,chapter_unlocked_text
    call print_text
.status:
    ld a,(combine_feedback)
    or a
    jr z,.hint
    dec a
    jr z,.unmatched
    ld a,(last_deduction)
    ld hl,deduction_names
    call pointer_at
    call notebook_result_line
    ld a,(last_deduction)
    ld hl,deduction_steps
    jr .next_line
.unmatched:
    ld de,no_deduction_text
    call notebook_result_line
    jr .chapter_hint
.hint:
    ld de,compare_instructions
    call notebook_result_line
.chapter_hint:
    ld a,(chapter)
    dec a
    ld hl,chapter_hints
.next_line:
    call pointer_at
    ld hl,12
    ld a,245
    call map_rect_start
    jp print_text

notebook_result_line:
    ld hl,12
    ld a,234
    call map_rect_start
    jp print_text
no_deduction_text: db "No match. Try related clues together.",0
compare_instructions: db "Select 2+ clues. Enter tests the link.",0
chapter_unlocked_text: db "New chapter. More leads are open.",0

clear_selection:
    xor a
    ld hl,selected_clues
    ld (hl),a
    ld de,selected_clues+1
    ld bc,CLUE_BYTES-1
    ldir
    ret

selection_check:
    ld hl,selected_clues
    jr flag_lookup
deduction_check:
    ld hl,deduction_flags
flag_lookup:
    push de
    ld e,a
    and 7
    push hl
    ld hl,direction_bits
    add hl,a
    ld b,(hl)
    pop hl
    ld a,e
    srl a
    srl a
    srl a
    add hl,a
    ld a,(hl)
    and b
    pop de
    ret

match_deduction:
    ld hl,selected_clues
    ld d,CLUE_BYTES
    ld e,0
.sum:
    ld a,(hl)
    ld b,8
.bits:
    rrca
    jr nc,.off
    inc e
.off:
    djnz .bits
    inc hl
    dec d
    jr nz,.sum
    ld a,e
    ld (evidence_selected),a
    ld de,deduction_table
    ld c,0
.recipe:
    ld a,(de)
    ld hl,chapter
    cp (hl)
    jr z,.eligible
    jr nc,.next
.eligible:
    inc de
    ld a,(evidence_selected)
    ld b,a
    ld a,(de)
    and 15
    cp b
    dec de
    jr nz,.next
    push de
    inc de
    inc de
    ex af,af'
.required:
    ld a,(de)
    call selection_check
    jr z,.skip
    inc de
    ex af,af'
    dec a
    jr z,.accept
    ex af,af'
    jr .required
.skip:
    pop de
.next:
    ex de,hl
    ld a,10
    add hl,a
    ex de,hl
    inc c
    ld a,c
    cp DEDUCTION_COUNT
    jr c,.recipe
    ld a,1
    ld (combine_feedback),a
    ret
.accept:
    pop de
    ld a,c
    ld (last_deduction),a
    call deduction_check
    ld a,(hl)
    or b
    ld (hl),a
    call clear_selection
    ld a,2
    ld (combine_feedback),a
    ld a,(chapter)
    push af
    call check_chapter
    pop af
    ld hl,chapter
    cp (hl)
    ret z
    ld a,3
    ld (combine_feedback),a
    ret

check_chapter:
    ld a,(chapter)
    cp CHAPTER_COUNT
    ret nc
    ld hl,chapter
    ld de,deduction_table
    ld c,0
.scan:
    ld a,(de)
    cp (hl)
    jr nz,.next
    push hl
    inc de
    ld a,(de)
    dec de
    bit 7,a
    jr nz,.optional
    ld a,c
    call deduction_check
    pop hl
    ret z
    jr .next
.optional:
    pop hl
.next:
    ex de,hl
    ld a,10
    add hl,a
    ex de,hl
    ld hl,chapter
    inc c
    ld a,c
    cp DEDUCTION_COUNT
    jr c,.scan
    ld a,(chapter)
    ld hl,chapter_extras
.seek:
    dec a
    jr z,.extras
.find_end:
    ld b,(hl)
    inc hl
    inc b
    jr nz,.find_end
    jr .seek
.extras:
    ld a,(hl)
    cp 255
    jr z,.advance
    push hl
    call clue_check
    pop hl
    ret z
    inc hl
    jr .extras
.advance:
    ld hl,chapter
    inc (hl)
    ret

case_choices:
    ld sp,STACK_TOP
    call mute_room_music
    ld a,CHOICE_SCREEN
    call show_background
.prompt:
    call wait_frame
    call redefine_requested
    bit 1,a
    jr nz,.cancel
    ld bc,$f7fe
    in a,(c)
    cpl
    bit 0,a
    jr nz,.report
    bit 1,a
    ld a,2
    jr nz,.ending
    in a,(c)
    cpl
    bit 2,a
    ld a,3
    jr nz,.ending
    in a,(c)
    cpl
    bit 3,a
    ld a,4
    jr nz,.ending
    jr .prompt
.report:
    ld a,FINAL_DEDUCTION
    call deduction_check
    ld a,0
    jr nz,.ending
    inc a
.ending:
    add a,ENDING_SCREEN
    call show_background
.wait:
    call wait_frame
    call read_controls
    bit 4,a
    jr z,.wait
    jp new_game
.cancel:
    call wait_frame
    call redefine_requested
    bit 1,a
    jr nz,.cancel
    call show_room
    jp game_loop

; Saves have a version and a room-pack signature. ROM I/O uses the NextZXOS
; workspace pages; the state and its staging buffer stay in fixed RAM.
SAVE_ACCESS_WRITE EQU $0e ; Write and create or replace.
DOS_ACCESS_DENIED EQU 8
DOS_READ_ONLY     EQU 24
NOTICE_SAVE_OK    EQU 14
NOTICE_SAVE_ERROR EQU 15
NOTICE_LOAD_ERROR EQU 38
NOTICE_SAVE_DENIED EQU 39

case_save:
    ld hl,$3146
    ld (save_blob),hl
    ld hl,SAVE_LAYOUT_TAG
    ld (save_blob+2),hl
    ld hl,save_fields
    ld de,save_payload
    call pack_save
    call case_io
    ld b,SAVE_ACCESS_WRITE
    ld ix,save_filename
    ld a,'*'
    rst $08
    db F_OPEN
    di
    jr c,.io_error
    ld (save_handle),a
    ld ix,save_blob
    ld bc,SAVE_SIZE
    rst $08
    db F_WRITE
    di
    call finish_save_io
    jr c,.io_error
    ld hl,SAVE_SIZE
    or a
    sbc hl,bc
    jr nz,.failed
    ld a,NOTICE_SAVE_OK
    jp set_notice
.io_error:
    cp DOS_ACCESS_DENIED
    jr z,.denied
    cp DOS_READ_ONLY
    jr nz,.failed
.denied:
    ld a,NOTICE_SAVE_DENIED
    jp set_notice
.failed:
    ld a,NOTICE_SAVE_ERROR
    jp set_notice

load_from_title:
    call read_save
    jr c,.failed
    call stop_audio
    jp restore_save
.failed:
    call case_load_pressed
    jr nz,.failed
    jp title_loop
case_load:
    call read_save
    jr c,.failed
    ld sp,STACK_TOP
    call stop_audio
    jp restore_save
.failed:
    ld a,NOTICE_LOAD_ERROR
    jp set_notice
read_save:
    call case_io
    ld b,1
    ld ix,save_filename
    ld a,'*'
    rst $08
    db F_OPEN
    di
    ret c
    ld (save_handle),a
    ld ix,save_blob
    ld bc,SAVE_SIZE
    rst $08
    db F_READ
    di
    call finish_save_io
    ret c
    ld hl,SAVE_SIZE
    or a
    sbc hl,bc
    jr z,.validate
    ld hl,SAVE_LEGACY_SIZE
    or a
    sbc hl,bc
    jr nz,.invalid
    ld a,(save_payload+4)
    or a
    jr z,.legacy_ammo
    ld a,6
.legacy_ammo:
    ld (save_extra),a
    xor a
    ld hl,save_extra+1
    ld (hl),a
    IF AMMO_BYTES>1
    ld de,save_extra+2
    ld bc,AMMO_BYTES-1
    ldir
    ENDIF
.validate:
    ld hl,(save_blob)
    ld de,$3146
    or a
    sbc hl,de
    jr nz,.invalid
    ld hl,(save_blob+2)
    ld de,SAVE_LAYOUT_TAG
    or a
    sbc hl,de
    jr nz,.invalid
    ld a,(save_payload)
    cp ROOM_COUNT
    jr nc,.invalid
    ld a,(save_payload+3)
    dec a
    cp CHAPTER_COUNT
    jr nc,.invalid
    or a
    ret
.invalid:
    scf
    ret

; Closing commits filesystem metadata. Keep the byte count and reject an
; error from either the transfer or the close before reporting success.
finish_save_io:
    push af
    push bc
    ld a,(save_handle)
    rst $08
    db F_CLOSE
    di
    pop bc
    jr c,.close_failed
    pop af
    ret
.close_failed:
    pop hl
    ret
case_io:
    nextreg $52,10
    nextreg $53,11
    ld iy,$5c3a
    ret

restore_save:
    ld hl,save_fields
    ld de,save_payload
    call unpack_save
    xor a
    ld (walk_left),a
    ld (shot_timer),a
    ld (notice),a
    ld (repeat_delay),a
    ld (hurt_timer),a
    ld (last_direction),a
    ld a,1
    ld (action_held),a
    call show_room
    jp game_loop

; DE is the serialized stream. Every field stores a fixed address and count.
pack_save:
    ld a,(hl)
    or a
    ret z
    ld b,0
    ld c,a
    inc hl
    ld a,(hl)
    inc hl
    push hl
    ld h,(hl)
    ld l,a
    ldir
    pop hl
    inc hl
    jr pack_save
unpack_save:
    ld a,(hl)
    or a
    ret z
    ld b,0
    ld c,a
    inc hl
    ld a,(hl)
    inc hl
    push hl
    ld h,(hl)
    ld l,a
    ex de,hl
    ldir
    ex de,hl
    pop hl
    inc hl
    jr unpack_save

save_fields:
    db 1 : dw room
    db 2 : dw player_x
    db 1 : dw chapter
    db 1 : dw armed
    db 1 : dw health
    db 1 : dw facing
    db 1 : dw baggage_retrieved
    db 1 : dw clue_count
    db 1 : dw remaining_required
    db CLUE_BYTES : dw clue_flags
    db 4 : dw deduction_flags
    db 2 : dw event_flags
    db ROOM_COUNT : dw defeated_cast
    db ROOM_COUNT : dw pushed_positions
    db ROOM_COUNT : dw pushed_positions+ROOM_COUNT
    db 10 : dw bindings
    db 1 : dw ammo
    db AMMO_BYTES : dw ammo_flags
    db 0
save_filename: db "FALCON.SAV",0
save_handle: db 0
save_blob: dw $3146,SAVE_LAYOUT_TAG
save_payload: ds 26+CLUE_BYTES+3*ROOM_COUNT
SAVE_LEGACY_SIZE EQU $-save_blob
save_extra: ds 1+AMMO_BYTES
SAVE_SIZE EQU $-save_blob

ambient_active: db 0
chapter: db 1
baggage_retrieved: db 0
case_keys_held: db 0
case_row: db 0
deduction_flags: ds 4
event_flags: ds 2
selected_clues: ds CLUE_BYTES
evidence_selected: db 0
last_deduction: db 0
combine_feedback: db 0
filed_rows: db 0
selected_rows: db 0
