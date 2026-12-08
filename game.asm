    DEVICE ZXSPECTRUMNEXT
    ORG $8000
    INCLUDE "build/design-constants.inc"

SCREEN_PAGE EQU 48
DEPTH_PAGE   EQU SCREEN_PAGE+10
F_OPEN       EQU $9a
F_READ       EQU $9d
F_WRITE      EQU $9e
F_CLOSE      EQU $9b
F_SEEK       EQU $9f
STACK_TOP   EQU $bff0
SPRITE_W    EQU 34
SPRITE_H    EQU 52
SPRITE_SIZE EQU SPRITE_W*SPRITE_H
WALK_FRAMES EQU 13
PROFILE_WALK_FRAMES EQU 21
FRAME_LINE  EQU 224
CLUE_NOTICE_FRAMES EQU 250
AMMO_BYTES EQU (ROOM_COUNT+7)/8

start:
    di
    ld sp,STACK_TOP
    nextreg $07,3
    nextreg $12,SCREEN_PAGE/2
    nextreg $15,0
    nextreg $16,0
    nextreg $17,0
    nextreg $1c,1
    nextreg $18,0
    nextreg $18,159
    nextreg $18,0
    nextreg $18,255
    nextreg $43,$10
    nextreg $40,0
    xor a
.palette:
    nextreg $41,a
    inc a
    jr nz,.palette
    nextreg $14,$e3
    nextreg $4a,0
    nextreg $68,$80
    nextreg $6b,0
    nextreg $70,$10
    nextreg $71,0
    nextreg $69,$80
    ld a,5
    call read_register
    and $37
    or $40
    nextreg $05,a
    xor a
    out ($fe),a
    call stop_audio
    call open_room_data
    ld a,TITLE_SCREEN
    call show_background

title_loop:
    call wait_frame
    call tick_theme
    IF CASE_MODE
    call case_load_pressed
    jp nz,load_from_title
    ENDIF
    call redefine_requested
    jr nz,title_keys
    call read_controls
    bit 4,a
    jr z,title_loop
    jr new_game

title_keys:
    call stop_audio
    call redefine_keys
    ld a,TITLE_SCREEN
    call show_background
    jr title_loop

new_game:
    call stop_audio
    xor a
    ld (room),a
    ld (clue_count),a
    ld hl,clue_flags
    ld de,clue_flags+1
    ld bc,CLUE_BYTES-1
    ld (hl),a
    ldir
    IF CASE_MODE
    call init_case
    ENDIF
    ld a,REQUIRED_CLUES
    ld (remaining_required),a
    xor a
    ld (armed),a
    ld (ammo),a
    ld (stride_leg),a
    ld (notice),a
    ld hl,ammo_flags
    ld (hl),a
    IF AMMO_BYTES>1
    ld de,ammo_flags+1
    ld bc,AMMO_BYTES-1
    ldir
    ENDIF
    ld (walk_left),a
    ld (facing),a
    ld (shot_timer),a
    ld (last_direction),a
    ld (repeat_delay),a
    ld (hurt_timer),a
    ld hl,defeated_cast
    ld (hl),a
    ld de,defeated_cast+1
    ld bc,ROOM_COUNT-1
    ldir
    call init_pushes
    ld a,MAX_HEALTH
    ld (health),a
    ld a,1
    ld (action_held),a
    ld a,SPAWN_X
    ld (player_x),a
    ld a,SPAWN_Y
    ld (player_y),a
    call show_room

game_loop:
    call wait_frame
    call tick_footstep
    call tick_clue_notice
    IF CASE_MODE
    call tick_room_music
    ENDIF
    call present_scene
    call animate_player
    call animate_cast
    ld a,(health)
    or a
    jr nz,.inputs
    call recover_detective
    jp game_loop
.inputs:
    call redefine_requested
    jp nz,game_keys
    call notebook_requested
    jp nz,case_file
    call atlas_requested
    jp nz,city_map
    IF CASE_MODE
    call case_actions
    ENDIF
    call read_controls
    ld (controls),a
    and $10
    jr z,.release_action
    ld a,(action_held)
    or a
    jr nz,.movement
    inc a
    ld (action_held),a
    call interact
    jr .movement
.release_action:
    ld (action_held),a
.movement:
    ld a,(controls)
    and 15
    ld c,a
    ld a,(last_direction)
    cp c
    jr nz,.new_direction
    ld a,(repeat_delay)
    or a
    jr z,.step
    dec a
    ld (repeat_delay),a
    jp .frame_end
.new_direction:
    ld a,c
    ld (last_direction),a
    xor a
    ld (repeat_delay),a
.step:
.move:
    ld a,(walk_left)
    or a
    jp nz,.frame_end
    ld hl,key_directions
    ld a,c
    add hl,a
    ld a,(hl)
    cp 255
    jp z,.frame_end
    ld b,a
    call move_player
.frame_end:
    call draw_pending
    jp game_loop

game_keys:
    IF CASE_MODE
    call mute_room_music
    ENDIF
    call redefine_keys
    call show_room
    jp game_loop

; Direction 0/1 changes floor X, 2/3 changes floor Y.
move_player:
    ld a,(shot_timer)
    or a
    ret nz
    ld a,b
    ld (next_facing),a
    ld hl,facing
    cp (hl)
    jr z,.target
    ld (hl),a
    push bc
    call draw_player
    pop bc
    ld a,b
.target:
    add a,a
    ld hl,walk_delta
    add hl,a
    ld a,(player_x)
    add a,(hl)
    ld d,a
    inc hl
    ld a,(player_y)
    add a,(hl)
    ld e,a
    ld a,(room_cols)
    ld c,a
    ld a,d
    cp c
    jr nc,.door_x
    ld a,(room_rows)
    ld c,a
    ld a,e
    cp c
    jr nc,.door_y
    push de
    ; Test the incoming direction bit for this step in the room record.
    ld hl,direction_bits
    ld a,b
    add hl,a
    ld c,(hl)
    call tile_index
    nextreg $56,SCREEN_PAGE+20
    ld hl,$c400
    add hl,a
    ld a,(hl)
    pop de
    and c
    ret nz
    call cast_blocks
    ret z
    xor a
    ld (moving_prop),a
    ld a,(next_facing)
    cp 4
    jr nc,.diagonal
    call try_push
    ret c
    jr .commit
.diagonal:
    push de
    call blocked_corner
    pop de
    ret z
.commit:
    push de
    call player_tile
    ld (player_previous),a
    pop de
    ld a,d
    ld (player_x),a
    ld a,e
    ld (player_y),a
    ld a,(next_facing)
    ld (facing),a
    cp 6
    ld a,WALK_FRAMES
    jr c,.pace
    ld a,PROFILE_WALK_FRAMES
.pace:
    ld (walk_total),a
    ld (walk_left),a
    ld a,(stride_leg)
    xor 1
    ld (stride_leg),a
    call start_footstep
    jp draw_player
.door_x:
    ld a,e
    jr .door
.door_y:
    ld a,d
.door:
    ld (exit_lateral),a
    ld a,b
    cp 4
    ret nc
    nextreg $56,SCREEN_PAGE+20
    ld hl,$c3c0
    ld a,b
    add a,a
    add a,a
    add a,b
    add hl,a
    ld c,(hl)
    ld a,c
    cp 255
    ret z
    IF CASE_MODE
    push hl
    push bc
    call case_door
    pop bc
    pop hl
    ret c
    ENDIF
    inc hl
    ld a,(exit_lateral)
    sub (hl)
    ret c
    inc hl
    cp (hl)
    ret nc
    inc hl
    add a,(hl)
    ld (exit_lateral),a
    inc hl
    ld d,(hl)
    ld a,c
    ld (room),a
    ld a,b
    ld (facing),a
    xor a
    ld (walk_left),a
    ld (notice),a
    ld a,d
    bit 1,b
    jr nz,.vertical_entry
    ld (player_x),a
    ld a,(exit_lateral)
    ld (player_y),a
    jp show_room
.vertical_entry:
    ld (player_y),a
    ld a,(exit_lateral)
    ld (player_x),a
    jp show_room

; Screen diagonals require both intervening tiles and the destination to be free.
blocked_corner:
    push de
    ld a,(player_y)
    ld e,a
    call blocked_live
    pop de
    ret z
    push de
    ld a,(player_x)
    ld d,a
    call blocked_live
    pop de
    ret z
blocked_live:
    call cast_blocks
    ret z
    ld a,e
    rlca
    rlca
    rlca
    rlca
    or d
    jp prop_at

interact:
    call refill_ammo
    ret z
    ld a,(room)
    or a
    jr nz,.evidence
    ld a,(player_x)
    cp PISTOL_X
    jr nz,.evidence
    ld a,(player_y)
    cp PISTOL_Y
    jr nz,.evidence
    ld a,(armed)
    or a
    jp nz,.fire
    inc a
    ld (armed),a
    ld a,6
    ld (ammo),a
    ld a,1
    ld a,1
    jp set_notice
.evidence:
    call player_tile
    ld c,a
    IF CASE_MODE
    jp case_interact
    ELSE
    ld a,(room)
    cp 5
    jr nz,.check_clue
    ld a,(story_target)
    cp c
    jp z,interact_exit
.check_clue:
    ENDIF
    ld a,(room_evidence_tile)
    cp c
    jp nz,.fire
    ld a,(room_evidence)
    call clue_check
    jr nz,.duplicate
    ld a,(room_evidence)
    ld hl,clue_rules
    add hl,a
    ld a,(hl)
    bit 2,a
    jr z,.check_pistol
    ld a,(clue_flags)
    bit 6,a
    jr z,.need_key
    jr .collect
.check_pistol:
    bit 1,a
    jr z,.collect
    ld a,(armed)
    or a
    jr z,.need_pistol
    call shoot
    ret c
.collect:
    ld a,(room_evidence)
    call clue_check
    ld a,(hl)
    or b
    ld (hl),a
    ld hl,clue_count
    inc (hl)
    ld a,(room_evidence)
    ld hl,clue_rules
    add hl,a
    bit 0,(hl)
    jr z,.filed
    ld hl,remaining_required
    dec (hl)
.filed:
    IF CASE_MODE
    call check_chapter
    ENDIF
    ld a,8
    jp set_notice

.duplicate:
    ld a,5
    jp set_notice
.need_pistol:
    ld a,2
    jp set_notice
.need_key:
    ld a,3
    jp set_notice
.fire:
    jp player_combat
animate_player:
    ld a,(shot_timer)
    or a
    jr z,.walk
    dec a
    ld (shot_timer),a
    jr .step
.walk:
    ld a,(walk_left)
    or a
    ret z
.step:
    ld a,(walk_left)
    or a
    jr z,.redraw
    dec a
    ld (walk_left),a
.redraw:
    jp draw_player

interact_exit:
    ld a,(remaining_required)
    or a
    jr z,.complete
    ld a,4
    jp set_notice
.complete:
    ; Abandon the return address from game_loop before changing screens.
    pop hl
    ld a,WIN_SCREEN
    call show_background
.release:
    call wait_frame
    call read_controls
    bit 4,a
    jr nz,.release
.again:
    call wait_frame
    call read_controls
    bit 4,a
    jr z,.again
    jp new_game

redefine_requested:
    ld bc,$effe
    in a,(c)
    cpl
    and 3
    bit 0,a
    ret

notebook_requested:
    ld bc,$fefe
    in a,(c)
    cpl
    and 8
    ret

; A binding contains the keyboard row selector followed by the key mask.
read_controls:
    ld ix,bindings
    ld e,0
    ld d,1
    ld h,5
.key:
    ld b,(ix+0)
    ld c,$fe
    in a,(c)
    cpl
    and (ix+1)
    jr z,.next
    ld a,e
    or d
    ld e,a
.next:
    inc ix
    inc ix
    sla d
    dec h
    jr nz,.key
    ld bc,$001f
    in a,(c)
    ; An undriven port can read $ff.
    cp $ff
    jr nz,.joystick
    xor a
.joystick:
    and 31
    or e
    ret

redefine_keys:
    ld a,KEY_SCREEN
    call show_background
    nextreg $56,19
    ld ix,bindings
    ld iy,$c000
    ld d,5
.prompt:
    push de
    push iy
    pop de
    ld hl,38
    ld a,176
    ld bc,110*256+14
    call blit_rect
    push de
    pop iy
    pop de
.release:
    call scan_key
    jr nz,.release
.capture:
    call scan_key
    jr z,.capture
    ld a,b
    ld (captured_row),a
    cp $7f
    jr nz,.check_clue_key
    ld a,e
    cp 4
    jr z,.release
    ld a,b
.check_clue_key:
    cp $fe
    jr nz,.check_digits
    ld a,e
    cp 8
    jr z,.release
    ld a,b
.check_digits:
    cp $ef
    jr nz,.check_duplicate
    ld a,e
    cp 3
    jr c,.release
.check_duplicate:
    IF CASE_MODE
    call case_reserved_key
    jr nz,.release
    ENDIF
    ld hl,bindings
.duplicate:
    push ix
    pop bc
    ld a,l
    cp c
    jr z,.accept
    ld a,(captured_row)
    cp (hl)
    inc hl
    jr nz,.skip_mask
    ld a,(hl)
    cp e
    jr z,.release
.skip_mask:
    inc hl
    jr .duplicate
.accept:
    ld a,(captured_row)
    ld (ix+0),a
    ld (ix+1),e
    inc ix
    inc ix
    dec d
    jr nz,.prompt
.finish:
    call scan_key
    jr nz,.finish
    ret

; Find the first pressed key. B = row, E = mask, Z = no key.
scan_key:
    ld bc,$fefe
.row:
    in a,(c)
    cpl
    and 31
    jr nz,.bit
    rlc b
    jr c,.row
    xor a
    ret
.bit:
    ld e,1
.find:
    srl a
    jr c,.found
    sla e
    jr .find
.found:
    ld a,b
    or a
    ret

read_register:
    ld bc,$243b
    out (c),a
    inc b
    in a,(c)
    ret

wait_frame:
    ld bc,$243b
    ld a,$1f
    out (c),a
    inc b
.leave:
    in a,(c)
    cp FRAME_LINE
    jr z,.leave
.enter:
    in a,(c)
    cp FRAME_LINE
    jr nz,.enter
    ret

show_room:
    xor a
    ld (drawn_count),a
    ld a,(room)
    call show_background
    ld hl,($c3f4)
    ld (room_cols),hl
    ld a,($c3f6)
    ld (story_target),a
    ld hl,($c3f7)
    ld (room_evidence_tile),hl
    xor a
    ld (notice_layers),a
    ld (moving_prop),a
    call save_notice_background
    call init_props
    call init_cast
    IF CASE_MODE
    call init_room_music
    call case_room_events
    ENDIF
    call draw_clue_patch
    call draw_ammo_patch
    call draw_status
    call draw_cues
    call reset_scene_buffers
    jp draw_scene

; Room records are eleven 16 KiB blocks, preceded by a four-byte version tag.
open_room_data:
    nextreg $52,10
    nextreg $53,11
    nextreg $56,SCREEN_PAGE
    ld ix,room_filename
    ld b,1
    ld a,'*'
    rst $08
    db F_OPEN
    di
    jp c,room_data_error
    ld (file_handle),a
    ld ix,$c000
    ld bc,4
    rst $08
    db F_READ
    di
    jp c,room_data_error
    ld a,b
    or a
    jp nz,room_data_error
    ld a,c
    cp 4
    jp nz,room_data_error
    ld hl,($c000)
    ld de,$414c
    or a
    sbc hl,de
    jp nz,room_data_error
    ld hl,($c002)
    ld de,$4350
    or a
    sbc hl,de
    jp nz,room_data_error
    ret

show_background:
    push af
    nextreg $69,0
    nextreg $12,SCREEN_PAGE/2
    ld a,SCREEN_PAGE
    ld (render_screen),a
    pop af
    nextreg $52,10
    nextreg $53,11
    ld d,a
    ld e,11
    mul d,e
    ld b,d
    ld c,e
    xor a
    srl b
    rr c
    rra
    srl b
    rr c
    rra
    ld d,a
    ld e,4
    ld ix,0
    ld a,(file_handle)
    rst $08
    db F_SEEK
    di
    jp c,room_data_error
    ld a,SCREEN_PAGE
    ld (load_page),a
.block:
    ld a,(load_page)
    nextreg $56,a
    inc a
    nextreg $57,a
    ld ix,$c000
    ld bc,$4000
    ld a,(file_handle)
    rst $08
    db F_READ
    di
    jp c,room_data_error
    ld a,b
    cp $40
    jp nz,room_data_error
    ld a,c
    or a
    jp nz,room_data_error
    ld a,(load_page)
    add a,2
    ld (load_page),a
    cp SCREEN_PAGE+22
    jr nz,.block
    ld hl,($c3fc)
    ld de,LAYOUT_TAG
    or a
    sbc hl,de
    jp nz,room_data_error
    ; The palette sits in the first 8 KiB page of the last read.
    nextreg $43,$50
    nextreg $40,0
    ld hl,$c000
    ld bc,512
.palette:
    ld a,(hl)
    nextreg $44,a
    inc hl
    dec bc
    ld a,b
    or c
    jr nz,.palette
    nextreg $43,$54
    call wait_frame
    nextreg $69,$80
    ret

room_data_error:
    nextreg $43,$10
    ld d,SCREEN_PAGE
    ld e,70
.strip:
    ld a,d
    nextreg $52,a
    inc a
    nextreg $53,a
    ld a,e
    nextreg $56,a
    inc a
    nextreg $57,a
    push de
    ld hl,$c000
    ld de,$4000
    ld bc,$4000
    ldir
    pop de
    inc d
    inc d
    inc e
    inc e
    ld a,d
    cp SCREEN_PAGE+10
    jr nz,.strip
    nextreg $69,$80
.stop:
    jr .stop

atlas_requested:
    ld bc,$7ffe
    in a,(c)
    cpl
    and 4
    ret

city_map:
    IF CASE_MODE
    call mute_room_music
    ENDIF
    ld a,(room)
    ld d,a
    ld e,9
    mul d,e
    ld hl,map_coords
    add hl,de
    ld (map_room_coord),hl
    IF CASE_MODE
    xor a
    ld (map_page),a
    ld a,MAP_SCREEN
    call show_background
    call plot_position
    call draw_case_map_details
    ELSE
    ld b,0
.choose:
    inc hl
    ld a,(hl)
    cp 255
    jr nz,.found
    inc hl
    inc hl
    inc b
    jr .choose
.found:
    ld a,b
    ld (map_page),a
.show:
    add a,MAP_SCREEN
    call show_background
    call plot_position
    call draw_map_name
    ENDIF
.release:
    call wait_frame
    call atlas_requested
    jr nz,.release
    call read_controls
    and $13
    jr nz,.release
.input:
    call wait_frame
    call atlas_requested
    jr nz,.close
    call read_controls
    bit 4,a
    jr nz,.close
    IF CASE_MODE
    jr .input
    ELSE
    bit 0,a
    jr nz,.next
    bit 1,a
    jr z,.input
    ld a,(map_page)
    or a
    jr nz,.previous
    ld a,3
.previous:
    dec a
    jr .page
.next:
    ld a,(map_page)
    inc a
    cp 3
    jr c,.page
    xor a
.page:
    ld (map_page),a
    jr .show
    ENDIF
.close:
    ld a,1
    ld (action_held),a
.map_up:
    call wait_frame
    call atlas_requested
    jr nz,.map_up
    call show_room
    jp game_loop

    IF !CASE_MODE
draw_map_name:
    ld a,(room)
    ld hl,map_areas
    add hl,a
    ld d,(hl)
    ld e,144
    mul d,e
    ld hl,$c000
    add hl,de
    ex de,hl
    nextreg $56,42
    ld hl,103
    ld a,241
    call map_rect_start
    ld b,144
.column:
    push hl
    ld a,(de)
    inc de
    ld c,8
.bit:
    rlca
    jr nc,.blank
    ld (hl),$fa
.blank:
    inc l
    dec c
    jr nz,.bit
    pop hl
    call next_rect_column
    djnz .column
    ret
    ENDIF

plot_position:
    ld hl,(map_room_coord)
    ld a,(map_page)
    ld e,a
    add a,a
    add a,e
    add hl,a
    ld e,(hl)
    inc hl
    ld d,(hl)
    ld a,d
    cp 255
    ret z
    inc hl
    ld a,(hl)
    sub 5
    push af
    ex de,hl
    ld de,-4
    add hl,de
    push hl
    ld d,$fa
    ld bc,9*256+11
    call fill_rect
    pop hl
    inc hl
    inc hl
    pop af
    add a,2
    ld d,0
    ld bc,5*256+7
    jp fill_rect

case_file:
    IF CASE_MODE
    jp case_notebook
    ELSE
    xor a
    ld (case_page),a
.show:
    ld a,(case_page)
    add a,CASE_SCREEN
    call show_background
    ld a,(case_page)
    ld hl,clue_flags
    add hl,a
    ld a,(hl)
    ld e,a
    ld d,74
    ld b,8
.line:
    srl e
    jr nc,.next
    push bc
    push de
    ld a,d
    ld d,$fa
    ld hl,36
    ld bc,8*256+7
    call fill_rect
    pop de
    pop bc
.next:
    ld a,d
    add a,17
    ld d,a
    djnz .line
.release:
    call wait_frame
    call notebook_requested
    jr nz,.release
    call read_controls
    or a
    jr nz,.release
.wait:
    call wait_frame
    call notebook_requested
    jr nz,.finish
    call read_controls
    bit 4,a
    jr nz,.action
    bit 0,a
    jr nz,.next_page
    bit 1,a
    jr z,.wait
    ld a,(case_page)
    or a
    jr z,.release
    dec a
    jr .open_page
.next_page:
    ld a,(case_page)
    cp 6
    jr z,.release
    inc a
.open_page:
    ld (case_page),a
    jr .show
.action:
    ld a,1
    ld (action_held),a
.finish:
    call wait_frame
    call notebook_requested
    jr nz,.finish
    call show_room
    jp game_loop

    ENDIF

; HL = x, A = y. Map the page for one 32-column slice of Layer 2.
map_rect_start:
    push de
    ld d,a
    ld a,l
    and 31
    or $40
    ld e,a
    srl h
    rr l
    srl h
    rr l
    srl h
    rr l
    srl h
    rr l
    srl h
    rr l
    ld a,(render_screen)
    add a,l
    call set_sprite_page
    ld h,e
    ld l,d
    pop de
    ret

next_rect_column:
    inc h
    ld a,h
    cp $60
    ret nz
    ld h,$40
    jp next_sprite_page

; BC = width:height, DE = column-major source. Returns DE past the source.
blit_rect:
    call map_rect_start
.column:
    push bc
    push hl
    ex de,hl
    ld b,0
    ldir
    ex de,hl
    pop hl
    call next_rect_column
    pop bc
    djnz .column
    ret

; BC = width:height, D = palette index.
fill_rect:
    call map_rect_start
.column:
    push bc
    push hl
.pixel:
    ld (hl),d
    inc l
    dec c
    jr nz,.pixel
    pop hl
    call next_rect_column
    pop bc
    djnz .column
    ret

; A is a clue ID. Return Z if available, HL = byte and B = its bit.
clue_check:
    cp CLUE_COUNT
    ret nc
    ld c,a
    and 7
    ld hl,direction_bits
    add hl,a
    ld b,(hl)
    ld a,c
    srl a
    srl a
    srl a
    ld hl,clue_flags
    add hl,a
    ld a,(hl)
    and b
    ret

draw_clue_patch:
    ld a,(room_evidence)
    cp CLUE_COUNT
    ret nc
    IF CASE_MODE
    call clue_active
    jr c,.patch
    ld a,(room_evidence)
    ENDIF
    call clue_check
    ret z
.patch:
    nextreg $56,ROOM_META
    ld hl,($c3b0)
    ld a,($c3b2)
    ld de,$d100
    ld bc,24*256+24
    jp blit_rect

draw_status:
    call draw_health
    nextreg $56,80
    ld hl,233
    ld a,228
    ld d,0
    ld bc,85*256+11
    call fill_rect
    ld a,(clue_count)
    ld b,'0'
.digit:
    cp 10
    jr c,.print
    sub 10
    inc b
    jr .digit
.print:
    add a,'0'
    ld (clue_tally+1),a
    ld a,b
    ld (clue_tally),a
    ld hl,239
    ld a,228
    call map_rect_start
    ld de,clue_tally
    call print_text
    ld hl,281
    ld a,240
    ld d,0
    ld bc,35*256+11
    call fill_rect
    ld a,(ammo)
    add a,'0'
    ld (ammo_text+2),a
    ld hl,281
    ld a,241
    call map_rect_start
    ld de,ammo_text
    call print_text
    ld a,(armed)
    or a
    ret z
    ld a,(room)
    or a
    ret nz
    ld hl,SHELF_X
    ld a,SHELF_Y
    ld de,shelf_pixels
    ld bc,20*256+13
    jp blit_rect

set_notice:
    ld (notice),a
    cp 8
    ld a,0
    jr nz,.set_timer
    ld a,CLUE_NOTICE_FRAMES
.set_timer:
    ld (clue_notice_timer),a
    jp invalidate_hud

tick_clue_notice:
    ld hl,clue_notice_timer
    ld a,(hl)
    or a
    ret z
    dec (hl)
    ret nz
    ld a,(notice)
    cp 8
    ret nz
    xor a
    jp set_notice

    IF !CASE_MODE
choose_lead:
    nextreg $56,ROOM_META
    ld a,(armed)
    or a
    ld a,0
    jr z,.fixed
    ld a,(remaining_required)
    or a
    ld a,FINAL_GOAL
    jr z,.fixed
    ld a,255
    ld (lead_route),a
    ld e,0
.next:
    ld a,e
    call clue_check
    jr nz,.skip
    ld a,e
    ld hl,clue_rules
    add hl,a
    ld a,(hl)
    bit 0,a
    jr z,.skip
    bit 2,a
    jr z,.candidate
    ld a,(clue_flags)
    bit 6,a
    jr z,.skip
.candidate:
    ld a,e
    inc a
    ld hl,$d480
    add hl,a
    ld a,(lead_route)
    and $fc
    ld b,a
    ld a,(hl)
    and $fc
    cp b
    jr nc,.skip
    ld a,e
    inc a
    ld (lead_goal),a
    ld a,(hl)
    ld (lead_route),a
.skip:
    inc e
    ld a,e
    cp CLUE_COUNT
    jr c,.next
    ld a,(lead_route)
    cp 255
    ret nz
    ld a,7
.fixed:
    ld (lead_goal),a
    ld hl,$d480
    add hl,a
    ld a,(hl)
    ld (lead_route),a
    ret

    ENDIF

draw_cues:
    IF !CASE_MODE
    call choose_lead
    ENDIF
    nextreg $56,80
    ld hl,37
    ld a,241
    ld d,0
    ld bc,188*256+11
    call fill_rect
    ld hl,39
    ld a,241
    call map_rect_start
    IF CASE_MODE
    call draw_case_controls
    jr .notice
    ENDIF
    ld a,(lead_route)
    cp 4
    jr c,.local
    and 3
    push hl
    ld hl,lead_directions
    call pointer_at
    pop hl
    call print_text
    ld de,goal_names
    jr .goal
.local:
    ld de,goal_local
.goal:
    push hl
    ex de,hl
    ld a,(lead_goal)
    call pointer_at
    pop hl
    call print_text
.notice:
    ld a,(notice)
    or a
    jp z,restore_notice_background
    cp 8
    jp z,draw_clue_card
    call restore_notice_background
    call mark_notice_background
    ld c,14
    ld hl,6
    ld a,5
    ld d,0
    ld b,254
    call fill_rect
    ld hl,260
    ld a,5
    ld d,0
    ld b,54
    call fill_rect
    ld hl,10
    ld a,8
    call map_rect_start
    push hl
    ld a,(notice)
    ld hl,notices
    dec a
    call pointer_at
    pop hl
    jp print_text

; Blit the room's pre-typeset, one-bit clue card at native resolution.
draw_clue_card:
    call mark_notice_background
    nextreg $56,ROOM_META
    ld hl,10
    ld a,5
    ld de,$d500
    call map_rect_start
    ld bc,300
.column:
    push bc
    push hl
    ld c,7
.byte:
    ld a,(de)
    inc de
    ld b,8
.pixel:
    rlca
    jr nc,.dark
    ld (hl),$fa
    jr .advance
.dark:
    ld (hl),0
.advance:
    inc l
    djnz .pixel
    dec c
    jr nz,.byte
    pop hl
    call next_rect_column
    pop bc
    dec bc
    ld a,b
    or c
    jr nz,.column
    ret

pointer_at:
    add a,a
    add hl,a
    ld e,(hl)
    inc hl
    ld d,(hl)
    ret

; DE = zero-terminated text, HL = mapped column start.
print_text:
.character:
    ld a,(de)
    inc de
    or a
    ret z
    sub 32
    push de
    push hl
    ld d,a
    ld e,14
    mul d,e
    ld hl,hud_glyphs
    add hl,de
    ex de,hl
    pop hl
    ld c,7
.column:
    push hl
    ld a,(de)
    inc de
    ld b,8
.pixel:
    rlca
    jr nc,.blank
    ld (hl),$fa
.blank:
    inc l
    djnz .pixel
    ld a,(de)
    inc de
    rlca
    jr nc,.ninth_blank
    ld (hl),$fa
.ninth_blank:
    inc l
    rlca
    jr nc,.tenth_blank
    ld (hl),$fa
.tenth_blank:
    pop hl
    call next_rect_column
    dec c
    jr nz,.column
    pop de
    jr .character

; Advance the framebuffer and depth MMU windows at each 32-line boundary.
draw_actor:
    ld a,(ix+ACT_UNDERBANK)
    nextreg $53,a
    ld a,(ix+ACT_W)
    ld (blit_width),a
    ld a,(ix+ACT_H)
    ld (blit_height),a
    ld a,(ix+ACT_Y)
    ld (sprite_foot),a
    ld (ix+ACT_Y),255
    ld l,(ix+ACT_X)
    ld h,(ix+ACT_X+1)
    ld e,(ix+ACT_DX)
    ld a,e
    add a,a
    sbc a,a
    ld d,a
    add hl,de
    ld a,(sprite_foot)
    inc a
    ld (.depth_limit+1),a
    dec a
    add a,(ix+ACT_DY)
    call map_rect_start
    ld (ix+ACT_ADDRESS),l
    ld (ix+ACT_ADDRESS+1),h
    ld a,(sprite_render_page)
    ld (ix+ACT_SCREEN),a
    ld (sprite_page),a
    ld a,(ix+ACT_BANK)
    nextreg $56,a
    push hl
    ld l,(ix+ACT_UNDER)
    ld h,(ix+ACT_UNDER+1)
    push hl
    ld e,(ix+ACT_SOURCE)
    ld d,(ix+ACT_SOURCE+1)
    ld a,d
    or e
    jr nz,.source
    ld a,(ix+ACT_POSE)
    add a,a
    ld hl,pose_addresses
    add hl,a
    ld e,(hl)
    inc hl
    ld d,(hl)
.source:
    push de
    pop ix
    pop de
    pop hl
    ld a,(render_screen)
    ld c,a
    ld a,(sprite_page)
    sub c
    add a,DEPTH_PAGE
    ld (sprite_depth_page),a
    nextreg $57,a
    push hl
    pop iy
    ld a,iyh
    or $a0
    ld iyh,a
    ld a,(blit_width)
    ld b,a
.column:
    push hl
    push iy
    ld a,(blit_height)
    ld c,a
.pixel:
    ld a,(hl)
    ld (de),a
    inc de
    ld a,(ix+0)
    or a
    jr z,.transparent
    ex af,af'
    ld a,(iy+0)
.depth_limit:
    cp 0                         ; Patched once per actor to foot Y + 1.
    jr nc,.transparent           ; Keep foreground scenery.
    ex af,af'
    ld (hl),a
.transparent:
    inc l
    inc ix
    inc iyl
    dec c
    jr nz,.pixel
    pop iy
    inc iyh
    jr nz,.depth_ready
    ld iyh,$e0
    ld a,(sprite_depth_page)
    inc a
    ld (sprite_depth_page),a
    nextreg $57,a
.depth_ready:
    pop hl
    inc h
    ld a,h
    cp $60
    jr nz,.screen_ready
    ld h,$40
    call next_sprite_page
.screen_ready:
    djnz .column
    ret

erase_actor:
    ld a,(ix+ACT_UNDERBANK)
    nextreg $53,a
    ld a,(ix+ACT_SCREEN)
    call set_sprite_page
    ld e,(ix+ACT_ADDRESS)
    ld d,(ix+ACT_ADDRESS+1)
    ld l,(ix+ACT_UNDER)
    ld h,(ix+ACT_UNDER+1)
    ld a,(ix+ACT_W)
.row:
    ld c,(ix+ACT_H)
    ld b,0
    ldir
    ex de,hl
    push af
    ld a,(ix+ACT_H)
    neg
    ld c,a
    ld b,0
    pop af
    add hl,bc
    ex de,hl
    dec a
    ret z
    push af
    ld a,d
    cp $60
    jr nz,.same_page
    ld d,$40
    call next_sprite_page
.same_page:
    pop af
    jr .row

; The room record stores the artwork-aligned foot position of each tile.
; During an animated step interpolate from the preceding tile, so all
; four walking axes follow the exact same floor used by props and exits.
projected_feet:
    nextreg $56,SCREEN_PAGE+20
    ld a,(player_x)
    ld d,a
    ld a,(player_y)
    ld e,a
    call tile_position
    ld (target_foot_x),hl
    ld (sprite_foot),a
    ld a,(walk_left)
    or a
    jr nz,.interpolate
    ld a,(sprite_foot)
    ret
.interpolate:
    ld a,(facing)
    add a,a
    ld hl,previous_tile
    add hl,a
    ld a,(player_x)
    add a,(hl)
    ld d,a
    inc hl
    ld a,(player_y)
    add a,(hl)
    ld e,a
    call tile_position
    push hl
    ld hl,sprite_foot
    sub (hl)
    call fraction_of_step
    ld hl,sprite_foot
    add a,(hl)
    ld (sprite_foot),a
    pop hl
    ld a,l
    ld hl,(target_foot_x)
    sub l
    call fraction_of_step
    ld e,a
    add a,a
    sbc a,a
    ld d,a
    ld hl,(target_foot_x)
    add hl,de
    ld a,(sprite_foot)
    ret

; D = grid X, E = grid Y. Returns HL = pixel X, A = pixel Y.
tile_position:
    call tile_index
    ld d,3
    ld e,a
    mul d,e
    ld hl,$c200
    add hl,de
    ld e,(hl)
    inc hl
    ld d,(hl)
    inc hl
    ld a,(hl)
    ex de,hl
    ret

; D = grid X, E = grid Y. Return the padded record index in A.
tile_index:
    ld a,d
    ld d,GRID_STRIDE
    mul d,e
    add a,e
    ret

; A = signed pixel displacement. Round |A| * walk_left / walk_total.
fraction_of_step:
    ld c,a
    bit 7,c
    jr z,.absolute
    neg
.absolute:
    ld d,a
    ld a,(walk_left)
    ld e,a
    mul d,e
    ld a,(walk_total)
    ld l,a
    ld h,0
    srl a
    ex de,hl
    add hl,a
    ld b,255
.div:
    inc b
    or a
    sbc hl,de
    jr nc,.div
    ld a,b
    bit 7,c
    ret z
    neg
    ret

direction_bits: db 1,2,4,8,16,32,64,128
key_directions: db 255,0,1,255,2,4,7,255,3,6,5,255,255,255,255,255
walk_delta: db 1,0, -1,0, 0,1, 0,-1, 1,1, -1,-1, 1,-1, -1,1
previous_tile: db -1,0, 1,0, 0,-1, 0,1, -1,-1, 1,1, -1,1, 1,-1
pose_addresses:
    dw $c000, $c000+SPRITE_SIZE, $c000+2*SPRITE_SIZE, $c000+3*SPRITE_SIZE

next_sprite_page:
    ld a,(sprite_render_page)
    inc a
set_sprite_page:
    ld (sprite_render_page),a
    nextreg $52,a
    ret

room_filename:  db "ROOMS.DAT",0
file_handle:    db 0
load_page:      db 0
exit_lateral:   db 0
notice:         db 0
lead_goal:      db 0
lead_route:     db 0
map_room_coord: dw 0
map_page:       db 0
sprite_depth_page: db 0
sprite_foot:    db 0
target_foot_x:  dw 0
room:           db 0
room_cols:      db 0
room_rows:      db 0
story_target:   db 0
player_x:       db 0
player_y:       db 0
player_previous: db 255
clue_count:     db 0
remaining_required: db 0
clue_flags:     ds CLUE_BYTES
room_evidence_tile: db 255
room_evidence:  db 255
clue_tally:     db "00/",48+CLUE_COUNT/10,48+CLUE_COUNT%10," CLUES",0
notice_layers: db 0
clue_notice_timer: db 0
case_page:      db 0
walk_total:     db WALK_FRAMES
armed:          db 0
ammo:           db 0
ammo_text:      db "A:0/6",0
ammo_flags:     ds AMMO_BYTES
shot_timer:     db 0
walk_left:      db 0
stride_leg:     db 0
facing:         db 0
next_facing:    db 0
controls:       db 0
action_held:    db 0
last_direction: db 0
repeat_delay:   db 0
sprite_page:    db 0
sprite_render_page: db 0
captured_row:   db 0
bindings:       db $df,1, $df,2, $fd,1, $fb,1, $7f,1
blit_width:     db 0
blit_height:    db 0
under_player EQU $6000
    INCLUDE "sound.asm"
    INCLUDE "actors.asm"
    INCLUDE "pursuit.asm"
    IF CASE_MODE
    INCLUDE "case.asm"
    ENDIF
    INCLUDE "pushables.asm"
    INCLUDE "room_ui.asm"
    INCLUDE "build/rooms.inc"
shelf_pixels:
    INCBIN "build/shelf.bin"
    ASSERT $ < $bf00
    INCLUDE "build/assets.inc"

    SAVENEX OPEN "LA-PI-Story.nex",start,STACK_TOP
    SAVENEX CORE 3,1,0
    SAVENEX CFG 0,0,0,0
    SAVENEX AUTO
    SAVENEX CLOSE
