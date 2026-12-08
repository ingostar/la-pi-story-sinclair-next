; Two independently movable props per room. Coordinates are packed Y:X tiles.
PROP_META       EQU $cf00
PROP_MOVES      EQU $cf20
PROP_TEXTURE    EQU 35
PROP_UNDER      EQU 36
PROP_SIZE       EQU 16
P_POSITION      EQU 0
P_WEIGHT        EQU 1
P_RADIUS_X      EQU 2
P_RADIUS_Y      EQU 3
P_WIDTH         EQU 4
P_HEIGHT        EQU 5
P_LEFT          EQU 6
P_TOP           EQU 7
P_NEAR          EQU 8
P_BITMAP        EQU 9
P_PHYSICAL_X    EQU 11
P_PHYSICAL_Y    EQU 12
P_NEAR_X        EQU 13

init_pushes:
    ld hl,pushed_positions
    ld de,pushed_positions+1
    ld (hl),255
    ld bc,ROOM_COUNT*2-1
    ldir
    ret

init_props:
    ; Move the room's texture page to a bank independent of the depth window.
    nextreg $56,SCREEN_PAGE+21
    nextreg $57,PROP_TEXTURE
    ld hl,$c000
    ld de,$e000
    ld bc,$2000
    ldir
    nextreg $56,ROOM_META
    ld hl,PROP_META
    ld de,prop0
    ld bc,PROP_SIZE*2
    ldir
    ld a,(room)
    add a,a
    ld hl,pushed_positions
    add hl,a
    ld (prop_save),hl
    ld a,(hl)
    cp 255
    jr z,.second
    ld (prop0+P_POSITION),a
.second:
    inc hl
    ld a,(hl)
    cp 255
    ret z
    ld (prop1+P_POSITION),a
    ret

; The tile is occupied when Z is set. IX identifies its prop.
prop_at:
    ld (prop_probe),a
    ld ix,prop0
    call prop_contains
    ret z
    ld ix,prop1
prop_contains:
    ld a,(ix+P_POSITION)
    cp 255
    jr z,.miss
    ld d,a
    ld a,(prop_probe)
    ld e,a
    call distance_x
    cp (ix+P_RADIUS_X)
    jr z,.vertical
    jr nc,.miss
.vertical:
    call distance_y
    cp (ix+P_RADIUS_Y)
    ret z
    jr nc,.miss
    xor a
    ret
.miss:
    or 1
    ret

distance_x:
    ld a,d
    and 15
    ld c,a
    ld a,e
    and 15
    sub c
    ret nc
    neg
    ret

distance_y:
    ld a,d
    and $f0
    ld c,a
    ld a,e
    and $f0
    sub c
    jr nc,.positive
    neg
.positive:
    rrca
    rrca
    rrca
    rrca
    ret

; Try moving into tile D,E. Carry means the detective must stop.
try_push:
    push de
    ld a,e
    rlca
    rlca
    rlca
    rlca
    or d
    call prop_at
    jp nz,.allow
    ld (push_item),ix
    xor a
    ld (push_slot),a
    ld hl,prop0
    push ix
    pop de
    or a
    sbc hl,de
    jr z,.check
    inc a
    ld (push_slot),a
.check:
    ; All possible anchor steps are screened at build time against the static room.
    ld a,(ix+P_POSITION)
    ld c,a
    and 15
    ld d,a
    ld a,c
    rrca
    rrca
    rrca
    rrca
    and 15
    ld e,a
    call tile_index
    nextreg $56,ROOM_META
    ld hl,PROP_MOVES
    ld c,a
    ld a,(push_slot)
    or a
    jr z,.table
    ld hl,PROP_MOVES+128
.table:
    ld a,c
    add hl,a
    ld b,(hl)
    ld a,(next_facing)
    ld hl,direction_bits
    add hl,a
    ld a,(hl)
    and b
    jp z,.deny
    ld a,(next_facing)
    ld hl,push_delta
    add hl,a
    ld a,(ix+P_POSITION)
    add a,(hl)
    ld (push_next),a
    call push_hits_other
    jr c,.deny
    ld ix,(push_item)
    ld a,(ix+P_POSITION)
    ld (push_before),a
    ld a,(push_next)
    ld (ix+P_POSITION),a
    ld a,(npc0+NPC_ROLE)
    cp 255
    jr z,.npc1
    ld a,(npc0+NPC_TILE)
    ld (prop_probe),a
    call prop_contains
    jr z,.undo
    ld a,(npc0+NPC_CHASE_TICKS)
    or a
    jr z,.npc1
    ld a,(npc0+NPC_PREVIOUS)
    ld (prop_probe),a
    call prop_contains
    jr z,.undo
.npc1:
    ld a,(npc1+NPC_ROLE)
    cp 255
    jr z,.commit
    ld a,(npc1+NPC_TILE)
    ld (prop_probe),a
    call prop_contains
    jr z,.undo
    ld a,(npc1+NPC_CHASE_TICKS)
    or a
    jr z,.commit
    ld a,(npc1+NPC_PREVIOUS)
    ld (prop_probe),a
    call prop_contains
    jr z,.undo
.commit:
    ld a,(push_slot)
    ld hl,(prop_save)
    add hl,a
    ld a,(push_next)
    ld (hl),a
    ld a,(ix+P_WEIGHT)
    ld c,a
    add a,a
    add a,c
    add a,4
    ld (repeat_delay),a
    ld a,(push_slot)
    inc a
    ld (moving_prop),a
.allow:
    pop de
    or a
    ret
.undo:
    ld a,(push_before)
    ld (ix+P_POSITION),a
.deny:
    pop de
    scf
    ret

push_hits_other:
    ld a,(push_slot)
    or a
    ld iy,prop1
    jr z,.other
    ld iy,prop0
.other:
    ld a,(iy+P_POSITION)
    cp 255
    jr z,.clear
    ld d,a
    ld a,(push_next)
    ld e,a
    call distance_x
    rlca
    rlca
    rlca
    ld b,a
    ld a,(ix+P_PHYSICAL_X)
    add a,(iy+P_PHYSICAL_X)
    cp b
    jr c,.clear
    call distance_y
    rlca
    rlca
    rlca
    ld b,a
    ld a,(ix+P_PHYSICAL_Y)
    add a,(iy+P_PHYSICAL_Y)
    cp b
    jr c,.clear
    scf
    ret
.clear:
    or a
    ret

; IY is prop, A is actor slot. Sprite origin follows the floor anchor.
snapshot_prop:
    call actor_ptr
    ld (ix+ACT_Y),255
    ld a,(iy+P_POSITION)
    cp 255
    ret z
    ld c,a
    and 15
    ld d,a
    ld a,c
    rrca
    rrca
    rrca
    rrca
    and 15
    ld e,a
    call tile_position
    add a,(iy+P_NEAR)
    ld (ix+ACT_X),l
    ld (ix+ACT_X+1),h
    ld (ix+ACT_Y),a
    ld a,(moving_prop)
    or a
    jr z,.finish
    dec a
    ld de,prop0
    jr z,.same
    ld de,prop1
.same:
    push iy
    pop hl
    or a
    sbc hl,de
    jr nz,.finish
    ld a,(walk_left)
    or a
    jr z,.finish
    ; The prop and detective use the same six-frame step interpolation.
    ld a,(push_before)
    ld c,a
    and 15
    ld d,a
    ld a,c
    rrca
    rrca
    rrca
    rrca
    and 15
    ld e,a
    call tile_position
    add a,(iy+P_NEAR)
    sub (ix+ACT_Y)
    push hl
    call fraction_of_step
    add a,(ix+ACT_Y)
    ld (ix+ACT_Y),a
    pop hl
    ld a,l
    sub (ix+ACT_X)
    call fraction_of_step
    ld e,a
    add a,a
    sbc a,a
    ld d,a
    ld l,(ix+ACT_X)
    ld h,(ix+ACT_X+1)
    add hl,de
    ld (ix+ACT_X),l
    ld (ix+ACT_X+1),h
.finish:
    ld (ix+ACT_BANK),PROP_TEXTURE
    ld a,(iy+P_BITMAP)
    ld (ix+ACT_SOURCE),a
    ld a,(iy+P_BITMAP+1)
    ld (ix+ACT_SOURCE+1),a
    ld a,(iy+P_WIDTH)
    ld (ix+ACT_W),a
    ld a,(iy+P_HEIGHT)
    ld (ix+ACT_H),a
    ld a,(iy+P_LEFT)
    ld (ix+ACT_DX),a
    ld a,(iy+P_TOP)
    ld (ix+ACT_DY),a
    ret

push_delta: db 1,-1,16,-16
prop0: ds PROP_SIZE
prop1: ds PROP_SIZE
prop_probe: db 0
prop_save: dw 0
push_item: dw 0
push_slot: db 0
push_next: db 0
push_before: db 0
moving_prop: db 0
pushed_positions: ds ROOM_COUNT*2
