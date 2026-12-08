; AY chip one supplies the title score and the detective's footsteps.
ay_register:
    ld bc,$fffd
    out (c),a
    ld b,$bf
    out (c),d
    ret

select_ay:
    ld bc,$fffd
    out (c),a
    ret

stop_audio:
    ld a,$ff
    call select_ay
    call mute_ay
    xor a
    ld (music_ticks),a
    ld (step_ticks),a
    ld (gunshot_ticks),a
    ld hl,title_music
    ld (music_cursor),hl
    ret

mute_ay:
    ld a,7
    ld d,$3f
    call ay_register
    ld d,0
    ld a,8
    call ay_register
    ld a,9
    call ay_register
    ld a,10
    jp ay_register

tick_theme:
    ld hl,music_ticks
    ld a,(hl)
    or a
    jr z,.note
    dec (hl)
    ld a,(hl)
    cp 5
    jr nz,.fade_lead
    ld a,10
    ld d,0
    jp ay_register
.fade_lead:
    cp 2
    ret nz
    ld a,(music_volume)
    or a
    ret z
    ld a,8
    ld d,8
    jp ay_register
.note:
    ld hl,(music_cursor)
    ld a,(hl)
    or a
    jr nz,.play
    ld hl,title_music
    ld a,(hl)
.play:
    ld (music_ticks),a
    inc hl
    ld d,(hl)
    inc hl
    ld a,(hl)
    or d
    ld a,0
    jr z,.lead_volume
    ld a,15
.lead_volume:
    ld (music_volume),a
    dec hl
    xor a
    ld e,4
.tones:
    push af
    ld d,(hl)
    call ay_register
    inc hl
    pop af
    inc a
    dec e
    jr nz,.tones
    ld a,6
    ld d,22
    call ay_register
    ld a,7
    ld d,$1c
    call ay_register
    ld a,(music_volume)
    ld d,a
    ld a,8
    call ay_register
    ld a,9
    ld d,12
    call ay_register
    ld d,(hl)
    inc hl
    ld (music_cursor),hl
    ld a,d
    or a
    jr z,.brush_volume
    ld d,10
.brush_volume:
    ld a,10
    jp ay_register

start_footstep:
    ld a,(gunshot_ticks)
    or a
    ret nz
    ld a,5
    ld (step_ticks),a
    ; Pan the impact across both sides of the AY stereo mix.
    ld a,7
    ld d,$12
    call ay_register
    ld d,178
    xor a
    call ay_register
    ld a,4
    call ay_register
    ld d,2
    ld a,1
    call ay_register
    ld a,5
    call ay_register
    ld a,(room)
    and 3
    add a,8
    ld d,a
    ld a,6
    call ay_register
    ld d,15
    jr step_volume

tick_footstep:
    ld hl,gunshot_ticks
    ld a,(hl)
    or a
    jr nz,.gunshot
    ld hl,step_ticks
    ld a,(hl)
    or a
    ret z
    dec (hl)
    ld a,(hl)
    ld d,a
    add a,a
    add a,d
    ld d,a
    jr step_volume
.gunshot:
    dec (hl)
    ld a,(hl)
    add a,a
    ld d,a
    ld a,6
    push de
    ld d,20
    call ay_register
    pop de
    jr step_volume

start_gunshot:
    xor a
    ld (step_ticks),a
    ld a,7
    ld (gunshot_ticks),a
    ld d,$12
    call ay_register
    ld d,175
    xor a
    call ay_register
    ld a,4
    call ay_register
    ld a,6
    ld d,6
    call ay_register
    ld a,1
    ld d,1
    call ay_register
    ld a,5
    call ay_register
    ld d,15
step_volume:
    ld a,8
    call ay_register
    ld a,10
    jp ay_register

music_volume: db 0
music_ticks: db 0
step_ticks: db 0
gunshot_ticks: db 0
music_cursor: dw title_music
    INCLUDE "build/theme.inc"
