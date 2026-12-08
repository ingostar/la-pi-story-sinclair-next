; Room metadata and rendering state for the detective and two supporting actors.
ROOM_META       EQU SCREEN_PAGE+20
BACK_SCREEN     EQU 24
BACK_UNDER_PAGE EQU 34
FRONT_UNDER_PAGE EQU 94
BACK_UNDER      EQU $6000
FRAME_STATE_SIZE EQU 1+ACT_COUNT+ACT_SIZE*ACT_COUNT
CAST_META       EQU $c500
CAST_TRACK      EQU $c510
NPC_SIZE        EQU 20
NPC_ROLE        EQU 0
NPC_LIMIT       EQU 1
NPC_HOSTILE     EQU 2
NPC_INDEX       EQU 3
NPC_TILE        EQU 4
NPC_SWING       EQU 5
NPC_COOLDOWN    EQU 6
NPC_DIRECTION   EQU 7
NPC_ATTACK      EQU 8
NPC_HP          EQU 9
NPC_STUN        EQU 10
NPC_SLOT        EQU 11
NPC_FALL        EQU 12
NPC_FALL_ART    EQU 13
NPC_WALK_POSE   EQU 18
NPC_RETRY       EQU 19
FALL_FRAMES     EQU 37

ACT_COUNT       EQU 5
ACT_SIZE        EQU 20
ACT_X           EQU 0
ACT_Y           EQU 2
ACT_BANK        EQU 3
ACT_POSE        EQU 4
ACT_ADDRESS     EQU 5
ACT_SCREEN      EQU 7
ACT_UNDER       EQU 8
ACT_UNDERBANK   EQU 10
ACT_W           EQU 11
ACT_H           EQU 12
ACT_DX          EQU 13
ACT_DY          EQU 14
ACT_SOURCE      EQU 15
ACT_SORT_Y      EQU 17

MAX_HEALTH      EQU 5
PUNCH           EQU 1
PISTOL          EQU 2

init_cast:
    nextreg $56,ROOM_META
    ld a,255
    ld (npc0+NPC_ROLE),a
    ld (npc1+NPC_ROLE),a
    ld hl,CAST_META
    ld iy,npc0
    call init_npc
    ld hl,CAST_META+4
    ld iy,npc1
    jp init_npc

init_npc:
    ld a,(hl)
    ld (iy+NPC_ROLE),a
    cp 255
    ret z
    inc hl
    ld a,(hl)
    ld (iy+NPC_LIMIT),a
    inc hl
    ld a,(hl)
    ld (iy+NPC_HOSTILE),a
    IF CASE_MODE
    inc hl
    ld a,(hl)
    call case_actor_active
    jr nc,.scheduled
    ld (iy+NPC_ROLE),255
    ret
.scheduled:
    ENDIF
    ld a,(room)
    ld hl,defeated_cast
    add hl,a
    ld a,(iy+NPC_SLOT)
    inc a
    and (hl)
    jr z,.active
    ld (iy+NPC_ROLE),255
    ret
.active:
    xor a
    ld (iy+NPC_INDEX),a
    ld (iy+NPC_SWING),a
    ld (iy+NPC_STUN),a
    ld (iy+NPC_FALL),a
    ld (iy+NPC_WALK_POSE),a
    ld (iy+NPC_CHASE_TICKS),a
    ld (iy+NPC_CHASE_DIR),a
    ld (iy+NPC_RETRY),a
    ld (iy+NPC_COOLDOWN),35
    ld (iy+NPC_HP),2
.find_spawn:
    call npc_frame
    inc hl
    inc hl
    inc hl
    ld c,(hl)
    call player_tile
    cp c
    jr z,.next_spawn
    ld a,(iy+NPC_SLOT)
    or a
    jr z,.props
    ld ix,npc0
    call npc_reserves
    jr z,.next_spawn
.props:
    ld a,c
    push bc
    call prop_at
    pop bc
    jr z,.next_spawn
    ld (iy+NPC_TILE),c
    ret
.next_spawn:
    ld a,(iy+NPC_INDEX)
    add a,PATROL_SAMPLES
    ld (iy+NPC_INDEX),a
    cp (iy+NPC_LIMIT)
    jr c,.find_spawn
    ld (iy+NPC_ROLE),255
    ret

; IY selects the NPC. HL points to its five-byte patrol frame in MMU 6.
npc_frame:
    ld d,5
    ld e,(iy+NPC_INDEX)
    mul d,e
    ld hl,CAST_TRACK
    ld a,(iy+NPC_SLOT)
    or a
    jr z,.offset
    ld hl,CAST_TRACK+$400
.offset:
    add hl,de
    ret

player_tile:
    ld a,(player_y)
    rlca
    rlca
    rlca
    rlca
    ld hl,player_x
    or (hl)
    ret

pack_tile:
    ld a,e
    swapnib
    or d
    ret

; Walking characters reserve the departing and arriving tiles until they settle.
cast_blocks:
    call pack_tile
cast_blocks_tile:
    push ix
    ld c,a
    ld ix,npc0
    call npc_reserves
    jr z,.done
    ld ix,npc1
    call npc_reserves
.done:
    pop ix
    ret

; C is a packed tile, IX is the character to test.
npc_reserves:
    ld a,(ix+NPC_ROLE)
    cp 255
    jr z,.free
    ld a,(ix+NPC_TILE)
    cp c
    ret z
    ld a,(ix+NPC_CHASE_TICKS)
    or a
    jr z,.free
    ld a,(ix+NPC_PREVIOUS)
    cp c
    ret
.free:
    or 1
    ret

animate_cast:
    ld hl,hurt_timer
    ld a,(hl)
    or a
    jr z,.update
    dec (hl)
.update:
    nextreg $56,ROOM_META
    ld iy,npc0
    call tick_npc
    ld iy,npc1
    jp tick_npc

tick_npc:
    ld a,(iy+NPC_ROLE)
    cp 255
    ret z
    ld a,(iy+NPC_FALL)
    or a
    jr nz,.fall
    ld a,(iy+NPC_STUN)
    or a
    jr z,.swing
    dec (iy+NPC_STUN)
    ret
.fall:
    dec (iy+NPC_FALL)
    jr nz,.fall_redraw
    ld (iy+NPC_ROLE),255
.fall_redraw:
    jp draw_player
.swing:
    ld a,(iy+NPC_SWING)
    or a
    jr z,.advance
    dec (iy+NPC_SWING)
    call draw_player
    ld a,(iy+NPC_SWING)
    cp 5
    jp z,npc_lands_hit
    ret
.advance:
    call move_npc
.try_attack:
    bit 0,(iy+NPC_HOSTILE)
    ret z
    ld a,(iy+NPC_COOLDOWN)
    or a
    jr z,.aim
    dec (iy+NPC_COOLDOWN)
    ret
.aim:
    call player_tile
    ld c,a
    ld a,(iy+NPC_TILE)
    call combat_line
    or a
    ret z
    ld (iy+NPC_DIRECTION),b
    ld (iy+NPC_ATTACK),PUNCH
    dec a
    jr z,.prepare
    ld (iy+NPC_ATTACK),PISTOL
.prepare:
    ld (iy+NPC_SWING),17
    ld (iy+NPC_COOLDOWN),84
    ret

npc_lands_hit:
    ld a,(hurt_timer)
    or a
    ret nz
    call player_tile
    ld c,a
    ld a,(iy+NPC_TILE)
    call combat_line
    or a
    ret z
    ld c,a
    ld a,(iy+NPC_DIRECTION)
    cp b
    ret nz
    ld a,(iy+NPC_ATTACK)
    cp PUNCH
    jr nz,.hurt
    ld a,c
    cp 1
    ret nz
.hurt:
    ld a,(health)
    or a
    ret z
    dec a
    ld (health),a
    ld a,30
    ld (hurt_timer),a
    jp invalidate_hud

; Trace one straight floor axis for up to four tiles.
; A = source XY, C = target XY (low nibble X). Return A = range, B = direction.
combat_line:
    ld (line_source),a
    ld a,(line_source)
    and 15
    ld d,a
    ld a,(line_source)
    rrca
    rrca
    rrca
    rrca
    and 15
    ld e,a
    ld a,(line_source)
    xor c
    and 15
    jr z,.vertical
    ld a,(line_source)
    xor c
    and $f0
    jr nz,.blocked
    ld a,c
    and 15
    ld b,0
    sub d
    jr nc,.range
    neg
    inc b
    jr .range
.vertical:
    ld a,c
    rrca
    rrca
    rrca
    rrca
    and 15
    ld b,2
    sub e
    jr nc,.range
    neg
    inc b
.range:
    or a
    ret z
    cp 5
    jr nc,.blocked
    ld (line_range),a
    ld (line_steps),a
    ld hl,direction_bits
    ld a,b
    add hl,a
    ld c,(hl)
    nextreg $56,ROOM_META
.advance:
    bit 1,b
    jr nz,.vertical_step
    bit 0,b
    jr nz,.west
    inc d
    jr .test
.west:
    dec d
    jr .test
.vertical_step:
    bit 0,b
    jr nz,.north
    inc e
    jr .test
.north:
    dec e
.test:
    push de
    call tile_index
    ld hl,$c400
    add hl,a
    ld a,(hl)
    pop de
    and c
    jr nz,.blocked
    push bc
    push de
    ld a,e
    rlca
    rlca
    rlca
    rlca
    or d
    call prop_at
    pop de
    pop bc
    jr z,.blocked
    ld hl,line_steps
    dec (hl)
    jr nz,.advance
    ld a,(line_range)
    or a
    ret
.blocked:
    xor a
    ret

player_combat:
    ld a,(shot_timer)
    or a
    ret nz
    ld a,5
    ld (best_range),a
    xor a
    ld (target_npc),a
    ld (target_npc+1),a
    ld iy,npc0
    call check_target
    ld iy,npc1
    call check_target
    ld a,(armed)
    or a
    ld a,PUNCH
    jr z,.kind
    ld a,PISTOL
.kind:
    ld (player_attack),a
    ld a,(best_range)
    cp 5
    jr z,.empty_air
    cp 1
    jr nz,.fire
    ld a,PUNCH
    ld (player_attack),a
.fire:
    call consume_shot
    ret c
    ld a,(target_direction)
    ld (facing),a
    ld iy,(target_npc)
    ld a,(player_attack)
    ld c,a
    ld a,(iy+NPC_HP)
    sub c
    jr z,.defeated
    jr c,.defeated
    ld (iy+NPC_HP),a
    ld (iy+NPC_STUN),14
    ld (iy+NPC_SWING),0
    ld (iy+NPC_COOLDOWN),30
    jp start_player_attack
.empty_air:
    call consume_shot
    ret c
    jp start_player_attack
.defeated:
    ld (iy+NPC_HP),0
    ld (iy+NPC_FALL),FALL_FRAMES
    ld a,(iy+NPC_ROLE)
    cp VOSS_ROLE
    ld c,0
    jr z,.fall_direction
    ld c,8
.fall_direction:
    ld a,(target_direction)
    dec a
    cp 2
    jr nc,.fall_style
    set 2,c
.fall_style:
    ld (iy+NPC_FALL_ART),c
    ld a,(room)
    ld hl,defeated_cast
    add hl,a
    ld a,(iy+NPC_SLOT)
    inc a
    or (hl)
    ld (hl),a
    jp start_player_attack

check_target:
    ld a,(iy+NPC_FALL)
    or a
    ret nz
    ld a,(iy+NPC_ROLE)
    cp 255
    ret z
    bit 0,(iy+NPC_HOSTILE)
    ret z
    call player_tile
    ld c,(iy+NPC_TILE)
    call combat_line
    or a
    ret z
    ld hl,best_range
    cp (hl)
    ret nc
    cp 1
    jr z,.choose
    ld c,a
    ld a,(armed)
    or a
    ret z
    ld a,c
.choose:
    ld (hl),a
    ld a,b
    ld (target_direction),a
    ld (target_npc),iy
    ret

; Scripted pistol interaction with the strongroom cabinet.
shoot:
    ld a,PISTOL
    ld (player_attack),a
    call consume_shot
    ret c
    call start_player_attack
    or a
    ret

consume_shot:
    ld a,(player_attack)
    cp PISTOL
    jr z,.pistol
    or a
    ret
.pistol:
    ld hl,ammo
    ld a,(hl)
    or a
    jr z,.empty
    dec (hl)
    call start_gunshot
    call invalidate_hud
    or a
    ret
.empty:
    ld a,35
    call set_notice
    scf
    ret

start_player_attack:
    xor a
    ld (walk_left),a
    ld a,8
    ld (shot_timer),a
    jp draw_player

draw_health:
    ld a,(health)
    ld c,a
    ld b,5
    ld hl,258
.pip:
    ld d,0
    ld a,c
    or a
    jr z,.draw
    dec c
    ld d,$e8
.draw:
    push hl
    push bc
    ld a,221
    ld bc,6*256+4
    call fill_rect
    pop bc
    pop hl
    ld a,9
    add hl,a
    djnz .pip
    ret

recover_detective:
    ld a,MAX_HEALTH
    ld (health),a
    xor a
    ld (room),a
    ld (walk_left),a
    ld (shot_timer),a
    ld (hurt_timer),a
    ld (facing),a
    ld a,SPAWN_X
    ld (player_x),a
    ld a,SPAWN_Y
    ld (player_y),a
    ld a,7
    ld (notice),a
    ld a,1
    ld (action_held),a
    jp show_room

; Mark dirty now. Draw once after the input, patrol and attack updates.
draw_player:
    ld a,1
    ld (scene_dirty),a
    ret

draw_pending:
    ld a,(scene_dirty)
    or a
    ret z
draw_scene:
    call begin_back_frame
    call erase_player
    call update_scene_hud
    xor a
    ld (scene_dirty),a
    call snapshot_player
    nextreg $56,ROOM_META
    ld iy,npc0
    ld a,1
    call snapshot_npc
    ld iy,npc1
    ld a,2
    call snapshot_npc
    ld iy,prop0
    ld a,3
    call snapshot_prop
    ld iy,prop1
    ld a,4
    call snapshot_prop
    ld ix,actors
    ld de,ACT_SIZE
    ld b,ACT_COUNT
.depth:
    ld a,(ix+ACT_Y)
    ld (ix+ACT_SORT_Y),a
    add ix,de
    djnz .depth
    call sort_props_at_player
.farthest:
    ld ix,actors+ACT_SORT_Y
    ld de,ACT_SIZE
    ld c,255
    ld b,ACT_COUNT
    ld hl,0
.choose:
    ld a,(ix+0)
    cp c
    jr nc,.next
    ld c,a
    ld h,l
.next:
    inc l
    add ix,de
    djnz .choose
    ld b,h
    inc c
    jp z,finish_back_frame
    ld a,(drawn_count)
    ld hl,draw_order
    add hl,a
    ld (hl),b
    inc a
    ld (drawn_count),a
    ld a,b
    call actor_ptr
    ld (ix+ACT_SORT_Y),255
    call draw_actor
    jr .farthest

actor_ptr:
    ld d,a
    ld e,ACT_SIZE
    mul d,e
    ld ix,actors
    add ix,de
    ret

snapshot_player:
    xor a
    call actor_ptr
    call character_shape
    call projected_feet
    ld (actors+ACT_X),hl
    ld (actors+ACT_Y),a
    ld a,(shot_timer)
    or a
    jr z,.walk_pose
    ld c,a
    ld a,(player_attack)
    cp PUNCH
    jr nz,.shooting
    ld a,c
    cp 7
    ld a,0
    jr nc,.pose
    ld a,7
    jr .pose
.shooting:
    ld a,c
    cp 7
    ld a,5
    jr nc,.pose
    inc a
    jr .pose
.walk_pose:
    ld a,(walk_left)
    or a
    jr z,.pose
    ld a,(stride_leg)
    add a,a
    inc a
    ld c,a
    ld a,(walk_total)
    srl a
    ld b,a
    ld a,(walk_left)
    cp b
    ld a,c
    jr nc,.pose
    inc a
.pose:
    ld c,a
    ld a,(facing)
    ld d,a
    ld e,8
    mul d,e
    ld a,e
    add a,c
    ld hl,player_art
    jr character_frame


snapshot_npc:
    call actor_ptr
    call character_shape
    ld (ix+ACT_Y),255
    ld a,(iy+NPC_ROLE)
    cp 255
    ret z
    call npc_walk_snapshot
.pose_ready:
    ld a,(iy+NPC_FALL)
    or a
    jr nz,.fall_pose
    ld a,(iy+NPC_SWING)
    or a
    jr z,.lookup
    ld a,(iy+NPC_DIRECTION)
    dec a
    cp 2
    ld c,0
    jr nc,.windup
    ld c,5
.windup:
    ld a,(iy+NPC_SWING)
    cp 7
    jr nc,.lookup
    ld a,(iy+NPC_ATTACK)
    add a,2
    add a,c
    ld c,a
    jr .lookup
.fall_pose:
    ld hl,fallen_art
    ld c,(iy+NPC_FALL_ART)
    cp 32
    jr nc,.fall_frame
    inc c
    cp 26
    jr nc,.fall_frame
    inc c
    cp 20
    jr nc,.fall_frame
    inc c
.fall_frame:
    ld a,c
    jr character_frame
.lookup:
    ld d,(iy+NPC_ROLE)
    ld e,20
    mul d,e
    ld a,e
    add a,c
    ld hl,cast_art
character_frame:
    ld d,a
    ld e,7
    mul d,e
    add hl,de
    ld a,(hl)
    ld (ix+ACT_BANK),a
    inc hl
    ld a,(hl)
    ld (ix+ACT_SOURCE),a
    inc hl
    ld a,(hl)
    ld (ix+ACT_SOURCE+1),a
    inc hl
    ld a,(hl)
    ld (ix+ACT_W),a
    inc hl
    ld a,(hl)
    ld (ix+ACT_H),a
    inc hl
    ld a,(hl)
    ld (ix+ACT_DX),a
    inc hl
    ld a,(hl)
    ld (ix+ACT_DY),a
    ret

character_shape:
    ld a,(render_buffer)
    or a
    ld a,FRONT_UNDER_PAGE
    jr z,.bank
    ld a,BACK_UNDER_PAGE
.bank:
    ld (ix+ACT_UNDERBANK),a
    ld (ix+ACT_W),SPRITE_W
    ld (ix+ACT_H),SPRITE_H
    ld (ix+ACT_DX),-SPRITE_W/2
    ld (ix+ACT_DY),2-SPRITE_H
    ld (ix+ACT_SOURCE),0
    ld (ix+ACT_SOURCE+1),0
    ret

; Back to front drawing requires front to back restoration of saved pixels.
erase_player:
    ld a,(drawn_count)
    or a
    ret z
    dec a
    ld (drawn_count),a
    ld hl,draw_order
    add hl,a
    ld a,(hl)
    call actor_ptr
    call erase_actor
    jr erase_player

; Keep one complete frame visible while erasing and redrawing into the other.
reset_scene_buffers:
    xor a
    ld (front_buffer),a
    ld (flip_pending),a
    ld (frame_state0),a
    ld (frame_state1),a
    ld a,(notice_layers)
    or a
    jr z,.status
    ld a,3
    ld (notice_layers),a
.status:
    ld a,(status_version)
    ld (written_status),a
    ld (written_status+1),a
    ld a,SCREEN_PAGE
    ld (copy_source),a
    ld a,BACK_SCREEN
    ld (copy_target),a
.copy:
    ld a,(copy_source)
    nextreg $52,a
    ld a,(copy_target)
    nextreg $53,a
    ld hl,$4000
    ld de,$6000
    ld bc,$2000
    ldir
    ld hl,copy_target
    inc (hl)
    ld hl,copy_source
    inc (hl)
    ld a,(hl)
    cp SCREEN_PAGE+10
    jr nz,.copy
    nextreg $53,BACK_UNDER_PAGE
    ret

begin_back_frame:
    ld a,(front_buffer)
    xor 1
    ld (render_buffer),a
    ld hl,frame_state0
    ld a,SCREEN_PAGE
    jr z,.select
    ld hl,frame_state1
    ld a,BACK_SCREEN
.select:
    ld (render_screen),a
    ld (frame_state_ptr),hl
    ld de,drawn_count
    ld bc,FRAME_STATE_SIZE
    ldir
    ld a,(render_buffer)
    or a
    ld hl,under_player
    ld de,under_npc0
    ld bc,under_npc1
    jr z,.buffers
    ld hl,BACK_UNDER
    ld de,BACK_UNDER+SPRITE_SIZE
    ld bc,BACK_UNDER+2*SPRITE_SIZE
.buffers:
    ld (actors+ACT_UNDER),hl
    ld (actors+ACT_SIZE+ACT_UNDER),de
    ld (actors+ACT_SIZE*2+ACT_UNDER),bc
    ld a,(render_buffer)
    add a,a
    add a,PROP_UNDER
    ld (actors+ACT_SIZE*3+ACT_UNDERBANK),a
    inc a
    ld (actors+ACT_SIZE*4+ACT_UNDERBANK),a
    ld hl,$6000
    ld (actors+ACT_SIZE*3+ACT_UNDER),hl
    ld (actors+ACT_SIZE*4+ACT_UNDER),hl
    ret

finish_back_frame:
    ld hl,drawn_count
    ld de,(frame_state_ptr)
    ld bc,FRAME_STATE_SIZE
    ldir
    ld a,1
    ld (flip_pending),a
    ret

present_scene:
    ld a,(flip_pending)
    or a
    ret z
    xor a
    ld (flip_pending),a
    ld a,(render_screen)
    srl a
    nextreg $12,a
    ld a,(render_buffer)
    ld (front_buffer),a
    ret

invalidate_hud:
    ld hl,status_version
    inc (hl)
    jp draw_player

update_scene_hud:
    ld a,(render_buffer)
    ld hl,written_status
    add hl,a
    ld a,(status_version)
    cp (hl)
    ret z
    ld (hl),a
    call draw_clue_patch
    call draw_ammo_patch
    call draw_status
    jp draw_cues

scene_dirty:       db 0
front_buffer:      db 0
render_buffer:     db 0
render_screen:     db SCREEN_PAGE
flip_pending:      db 0
status_version:    db 0
written_status:    ds 2
copy_source:       db 0
copy_target:       db 0
frame_state_ptr:   dw 0
frame_state0:      ds FRAME_STATE_SIZE
frame_state1:      ds FRAME_STATE_SIZE
health:            db MAX_HEALTH
hurt_timer:        db 0
player_attack:     db PUNCH
line_source:       db 0
line_range:        db 0
line_steps:        db 0
best_range:        db 0
target_direction:  db 0
target_npc:        dw 0
defeated_cast:     ds ROOM_COUNT

npc0: db 255,0,0,0,0,0,0,0,0,0,0,0
      ds NPC_SIZE-12
npc1: db 255,0,0,0,0,0,0,0,0,0,0,1
      ds NPC_SIZE-12

drawn_count: db 0
draw_order: ds ACT_COUNT
actors:
    ds ACT_UNDER
    dw under_player
    ds ACT_SIZE-ACT_UNDER-2
    ds ACT_UNDER
    dw under_npc0
    ds ACT_SIZE-ACT_UNDER-2
    ds ACT_UNDER
    dw under_npc1
    ds ACT_SIZE-ACT_UNDER-2
    ds ACT_SIZE*2
under_npc0 EQU under_player+SPRITE_SIZE
under_npc1 EQU under_player+2*SPRITE_SIZE
