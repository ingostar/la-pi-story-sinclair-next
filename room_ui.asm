; Room artwork under transient clue cards. Each RAM page keeps four strips.
save_notice_background:
    xor a
    jr copy_notice_background
restore_notice_background:
    call notice_layer_mask
    ld hl,notice_layers
    and (hl)
    ret z
    xor (hl)
    ld (hl),a
    ld a,1
copy_notice_background:
    ld (restore_notice),a
    ld bc,10*256
.strip:
    push bc
    ld a,(render_screen)
    add a,c
    nextreg $52,a
    ld a,c
    srl a
    srl a
    ld hl,notice_pages
    add hl,a
    ld a,(hl)
    nextreg $53,a
    ld a,c
    and 3
    ld d,a
    ld e,7
    mul d,e
    ld a,e
    add a,$60
    ld d,a
    ld e,0
    ld hl,$4005
    ld b,32
.column:
    push bc
    push hl
    ld bc,56
    ld a,(restore_notice)
    or a
    jr z,.store
    ex de,hl
    ldir
    ex de,hl
    jr .column_done
.store:
    ldir
.column_done:
    pop hl
    inc h
    pop bc
    djnz .column
    pop bc
    inc c
    djnz .strip
    ret

mark_notice_background:
    call notice_layer_mask
    ld hl,notice_layers
    or (hl)
    ld (hl),a
    ret

notice_layer_mask:
    ld a,(render_screen)
    cp BACK_SCREEN
    ld a,1
    ret nz
    inc a
    ret

AMMO_META EQU $dd80
AMMO_PATCH EQU AMMO_META+4

; Resolve the saved pickup bit for this room. HL and B can update it.
ammo_collected:
    ld a,(room)
    ld c,a
    and 7
    ld hl,direction_bits
    add hl,a
    ld b,(hl)
    ld a,c
    srl a
    srl a
    srl a
    ld hl,ammo_flags
    add hl,a
    ld a,(hl)
    and b
    ret

refill_ammo:
    nextreg $56,ROOM_META
    ld a,(AMMO_META)
    or a
    jr z,.skip
    dec a
    ld c,a
    call player_tile
    cp c
    jr nz,.skip
    call ammo_collected
    jr nz,.skip
    ld a,(armed)
    or a
    ret z
    ld a,(ammo)
    cp 6
    jr nc,.full
    ld a,(hl)
    or b
    ld (hl),a
    ld a,6
    ld (ammo),a
    ld a,36
    call set_notice
    xor a
    ret
.full:
    ld a,37
    call set_notice
    xor a
    ret
.skip:
    or 1
    ret

draw_ammo_patch:
    call ammo_collected
    ret z
    nextreg $56,ROOM_META
    ld a,(AMMO_META)
    or a
    ret z
    ld hl,(AMMO_META+1)
    ld a,(AMMO_META+3)
    ld de,AMMO_PATCH
    ld bc,14*256+12
    jp blit_rect

; A prop's nearest edge slopes away on either side of its front corner.
; Compare against that edge at the detective's foot column.
sort_props_at_player:
    ld ix,actors+ACT_SIZE*3
    ld iy,prop0
    call .prop
    ld ix,actors+ACT_SIZE*4
    ld iy,prop1
.prop:
    ld a,(ix+ACT_Y)
    cp 255
    ret z
    ld l,(ix+ACT_X)
    ld h,(ix+ACT_X+1)
    ld e,(iy+P_NEAR_X)
    ld a,e
    add a,a
    sbc a,a
    ld d,a
    add hl,de
    ld de,(actors+ACT_X)
    or a
    sbc hl,de
    jr nc,.distance
    ex de,hl
    ld hl,0
    or a
    sbc hl,de
.distance:
    ld a,h
    or a
    jr nz,.limit
    ld a,l
    cp 52
    jr c,.scale
.limit:
    ld a,52
.scale:
    ld d,11
    ld e,a
    mul d,e
    ex de,hl
    ld de,26
    ld c,255
.divide:
    inc c
    or a
    sbc hl,de
    jr nc,.divide
    ld a,(ix+ACT_Y)
    sub c
    dec a
    ld (ix+ACT_SORT_Y),a
    ret

restore_notice: db 0
notice_pages: db 16,17,95

    IF CASE_MODE
draw_case_map_details:
    nextreg $56,42
    ld a,(room)
    ld b,180
    call .name
    ld a,(room)
    ld d,a
    ld e,4
    mul d,e
    ld iy,case_map_exits
    add iy,de
    ld bc,194*256+4
.exit:
    push bc
    ld a,(iy+0)
    call .name
    inc iy
    pop bc
    ld a,b
    add a,14
    ld b,a
    dec c
    jr nz,.exit
    ret
.name:
    ld hl,case_map_names
    call pointer_at
    push bc
    ex de,hl
    ld de,map_name_buffer
    ld bc,35
    ldir
    pop bc
    ld de,map_name_buffer
    ld a,b
    ld hl,55
    call map_rect_start
    nextreg $56,80
    call print_text
    nextreg $56,42
    ret
map_name_buffer: ds 35

notebook_progress:
    nextreg $56,80
    ld hl,8
    xor a
    call map_rect_start
    ld d,(hl)
    ld hl,9
    xor a
    ld bc,191*256+22
    push de
    call fill_rect
    pop de
    ld hl,200
    xor a
    ld bc,104*256+22
    call fill_rect
    ld a,(clue_count)
    ld hl,progress_clues
    call .digits
    ld hl,deduction_flags
    ld de,4*256
.byte:
    ld a,(hl)
    inc hl
    ld b,8
.bit:
    rrca
    jr nc,.off
    inc e
.off:
    djnz .bit
    dec d
    jr nz,.byte
    ld a,e
    ld hl,progress_deductions
    call .digits
    ld a,(chapter)
    ld hl,progress_chapter
    call .digits
    ld hl,12
    ld a,12
    call map_rect_start
    ld de,progress_text
    jp print_text
.digits:
    ld b,'0'
.tens:
    cp 10
    jr c,.ones
    sub 10
    inc b
    jr .tens
.ones:
    ld (hl),b
    inc hl
    add a,'0'
    ld (hl),a
    ret
progress_text: db "Clues "
progress_clues: db "00/",'0'+CLUE_COUNT/10,'0'+CLUE_COUNT%10,"  Links "
progress_deductions: db "00/",'0'+DEDUCTION_COUNT/10,'0'+DEDUCTION_COUNT%10,"  Ch "
progress_chapter: db "00/",'0'+CHAPTER_COUNT/10,'0'+CHAPTER_COUNT%10,0
    ENDIF
