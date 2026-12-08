; Search around occupied tiles, then interpolate between reserved endpoints.
NPC_CHASE_TICKS EQU 14
NPC_PREVIOUS    EQU 16
NPC_CHASE_DIR   EQU 17
NPC_STEP_UPDATES EQU 26
NPC_POSE_PERIOD EQU 18
PATROL_SAMPLES  EQU 12

move_npc:
    ld a,(iy+NPC_CHASE_TICKS)
    or a
    jr z,.route
    dec (iy+NPC_CHASE_TICKS)
    jp .animate
.route:
    ld a,(iy+NPC_RETRY)
    or a
    jr z,.ready
    dec (iy+NPC_RETRY)
    ret
.ready:
    call player_tile
    ld (chase_player),a
    ld c,a
    ld a,255
    ld (chase_corner_x),a
    ld (chase_corner_y),a
    ld a,(walk_left)
    or a
    ld a,255
    jr z,.player_set
    ld a,(player_previous)
.player_set:
    ld (chase_player_previous),a
    cp 255
    jr z,.goal
    ld b,a
    ld a,(facing)
    cp 4
    jr c,.goal
    ld a,b
    xor c
    and $0f
    xor c
    ld (chase_corner_x),a
    xor b
    xor c
    ld (chase_corner_y),a
.goal:
    ld a,c
    ld (chase_goal),a
    bit 1,(iy+NPC_HOSTILE)
    jr nz,.search
    ld a,(iy+NPC_LIMIT)
    cp PATROL_SAMPLES
    ret z
    call npc_frame
    inc hl
    inc hl
    inc hl
    ld a,(hl)
    ld (chase_goal),a
    cp (iy+NPC_TILE)
    jr z,.next_waypoint
    ld a,(chase_player)
    cp (hl)
    jr z,.next_waypoint
    ld a,(chase_player_previous)
    cp (hl)
    jr nz,.search
.next_waypoint:
    ld a,(iy+NPC_INDEX)
    add a,PATROL_SAMPLES
    cp (iy+NPC_LIMIT)
    jr c,.store_index
    xor a
.store_index:
    ld (iy+NPC_INDEX),a
    ret
.search:
    call find_chase_step
    jr c,.blocked
    ld e,a
    ld d,0
    ld hl,pursuit_delta
    add hl,de
    ld a,(iy+NPC_TILE)
    ld (iy+NPC_PREVIOUS),a
    add a,(hl)
    ld hl,chase_player
    cp (hl)
    jr z,.stationary
    ld (iy+NPC_TILE),a
    ld (iy+NPC_CHASE_DIR),e
    ld (iy+NPC_CHASE_TICKS),NPC_STEP_UPDATES
.animate:
    ld a,(iy+NPC_WALK_POSE)
    inc a
    cp NPC_POSE_PERIOD
    jr c,.store_pose
    xor a
.store_pose:
    ld (iy+NPC_WALK_POSE),a
    jp draw_player
.blocked:
    bit 1,(iy+NPC_HOSTILE)
    call z,.next_waypoint
.stationary:
    ld (iy+NPC_RETRY),5
    ld (iy+NPC_WALK_POSE),0
    ret

find_chase_step:
    ld hl,pursuit_seen
    ld (hl),255
    ld de,pursuit_seen+1
    ld bc,255
    ldir
    ld a,(iy+NPC_TILE)
    ld hl,pursuit_seen
    add hl,a
    ld (hl),254
    ld (chase_queue),a
    xor a
    ld (chase_head),a
    inc a
    ld (chase_tail),a
    ld ix,npc1
    ld a,(iy+NPC_SLOT)
    or a
    jr z,.next
    ld ix,npc0
.next:
    ld hl,chase_head
    ld a,(chase_tail)
    cp (hl)
    jr nz,.pop
    scf
    ret
.pop:
    ld a,(hl)
    inc (hl)
    ld hl,chase_queue
    add hl,a
    ld a,(hl)
    ld (chase_current),a
    ld hl,pursuit_seen
    add hl,a
    ld a,(hl)
    ld (chase_first),a
    xor a
    ld (chase_direction),a
.neighbor:
    ld a,(chase_current)
    call chase_unpack
    ld a,(chase_direction)
    add a,a
    ld hl,walk_delta
    add hl,a
    ld a,d
    add a,(hl)
    ld d,a
    inc hl
    ld a,e
    add a,(hl)
    ld e,a
    ld a,(room_cols)
    cp d
    jp c,.skip
    jp z,.skip
    ld a,(room_rows)
    cp e
    jp c,.skip
    jr z,.skip
    ld a,e
    swapnib
    or d
    ld (chase_candidate),a
    ld hl,pursuit_seen
    add hl,a
    ld a,(hl)
    cp 255
    jr nz,.skip
    ld a,(chase_candidate)
    ld c,a
    call npc_reserves
    jr z,.skip
    ld a,(chase_player_previous)
    cp c
    jr z,.skip
    ld a,(chase_corner_x)
    cp c
    jr z,.skip
    ld a,(chase_corner_y)
    cp c
    jr z,.skip
    ld a,(chase_player)
    cp c
    jr nz,.floor
    bit 1,(iy+NPC_HOSTILE)
    jr z,.skip
.floor:
    call tile_index
    ld hl,$c400
    add hl,a
    ld b,(hl)
    ld a,(chase_direction)
    ld hl,direction_bits
    add hl,a
    ld a,(hl)
    and b
    jr nz,.skip
    ld a,(chase_candidate)
    push ix
    call prop_at
    pop ix
    jr z,.skip
    ld a,(chase_first)
    cp 254
    jr nz,.first
    ld a,(chase_direction)
.first:
    ld b,a
    ld a,(chase_candidate)
    ld hl,chase_goal
    cp (hl)
    jr z,.found
    ld hl,pursuit_seen
    add hl,a
    ld (hl),b
    ld b,a
    ld hl,chase_tail
    ld a,(hl)
    inc (hl)
    ld hl,chase_queue
    add hl,a
    ld (hl),b
.skip:
    ld hl,chase_direction
    inc (hl)
    ld a,(hl)
    cp 4
    jp c,.neighbor
    jp .next
.found:
    ld a,b
    or a
    ret

chase_unpack:
    ld e,a
    and 15
    ld d,a
    ld a,e
    swapnib
    and 15
    ld e,a
    ret

npc_walk_snapshot:
    ld a,(iy+NPC_TILE)
    call chase_unpack
    call tile_position
    ld (ix+ACT_X),l
    ld (ix+ACT_X+1),h
    ld (ix+ACT_Y),a
    ld a,(iy+NPC_CHASE_DIR)
    ld hl,chase_facing
    add hl,a
    ld c,(hl)
    ld a,(iy+NPC_CHASE_TICKS)
    or a
    ret z
    push bc
    ld hl,(walk_total)
    push hl
    ld hl,walk_left
    ld a,(hl)
    push af
    ld a,(iy+NPC_CHASE_TICKS)
    ld (hl),a
    ld a,NPC_STEP_UPDATES
    ld (walk_total),a
    ld a,(iy+NPC_PREVIOUS)
    call chase_unpack
    call tile_position
    push hl
    sub (ix+ACT_Y)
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
    pop af
    ld (walk_left),a
    pop hl
    ld a,l
    ld (walk_total),a
    pop bc
    ld a,(iy+NPC_WALK_POSE)
    cp NPC_POSE_PERIOD/2
    jr nc,.early
    inc c
.early:
    inc c
    ret

pursuit_delta: db 1,-1,16,-16
chase_facing: db 0,5,5,0
chase_head: db 0
chase_tail: db 0
chase_goal: db 0
chase_player: db 0
chase_player_previous: db 0
chase_corner_x: db 0
chase_corner_y: db 0
chase_current: db 0
chase_first: db 0
chase_direction: db 0
chase_candidate: db 0
chase_queue: ds 121
pursuit_seen: ds 256
