"""Build a stock NTSC Atari 2600 Tigervision 3F cartridge. Requires py65."""
from pathlib import Path
from math import cos, sin, pi
from py65.assembler import Assembler
from py65.devices.mpu6502 import MPU
from py65.utils.addressing import AddressParser

# 80-81 fixed-point player position; 82 heading; 83 trigger latch.
# 84-85 ROM cell index; 86-87 view pointer; 88-89 movement delta.
# 8a-8c raster state; 8d elapsed frame high byte; 90-91 candidate position; 92-94 cached view.
# a0-b7 and b8-cf hold the two halves of the TIA playfield.
# de enemy mask, df defeated flags, e8 frame, e9 health, ea damage flash,
# eb enemy flag, ec shot timer. The CPU stack grows down from ff.
# f5 holds the selected 3F graphics bank and f8 the high score clock byte.
# TIA I/O uses its $40 mirror. The 3F mapper intercepts writes to $00-$3F.
SOURCE = """
reset:
    ldy #0
    beq initialize
retry_game:
    ldy #2
    bne initialize
soft_reset:
    ldy #1
initialize:
    sei
    cld
    ldx #255
    txs
    lda #0
clear_ram:
    sta $00,x
    dex
    sta $00,x
    dex
    bmi clear_ram
    ldx #$6c
clear_tia:
    sta $00,x
    dex
    cpx #$43
    bne clear_tia
    cpy #0
    beq enter_title
reset_wait:
    lda $0284
    bne reset_wait
    sta $42
    sta $42
    sta $42
    cpy #2
    beq start_game
enter_title:
    lda #242
    sta $3f
    jsr $f6c0
start_game:
    sta $3f
    lda #5
    sta $e9
    sta $ee
    lda #$37
    sta $45
    lda #40
    sta $80
    lda #84
    sta $81
    lda #255
    sta $94
    lda #$f1
    sta $97
    jsr camera
    jsr enemy
frame:
    lda #2
    sta $41
    sta $40
    sta $42
    sta $42
    sta $42
    lda #0
    sta $40
    ldy #8
    sta $42
place_gun:
    dey
    bne place_gun
    sta $51
    lda #$44
    sta $47
    lda $e4
    sta $44
    lda $e5
    sta $46
    ldx $ee
    cpx #15
    bcc orb_position_ready
    ldx #14
orb_position_ready:
    ldy $e6
    sta $42
place_target:
    dey
    bne place_target
    sta $50
    txa
    tay
    sta $42
place_fireball:
    dey
    bne place_fireball
    sta $53
    sta $42
    lda #38
    sta $0296
    lda $95
    cmp #1
    bne floor_detail
    jsr finish_view
    lda #0
    sta $95
floor_detail:
    ldx #0
    lda $80
    cmp #56
    bcs detail_ready
    lda $82
    bne detail_ready
    dex
detail_ready:
    stx $8a
blank:
    lda $0284
    bne blank
    lda #255
    bit $f8
    bpl set_wall_light
    lda #$f2
set_wall_light:
    sta $9a
    lda #0
    bit $f7
    bpl viewport_edges
    lda #$f0
viewport_edges:
    sta $4d
    lda #1
    sta $4a
    lda #0
    ldy #127
    sta $42
    sta $41
picture:
    ldx rows,y
    lda $a0,x
    sta $4e
    lda $b0,x
    sta $4f
    lda ($9e),y
    and $e7
    sta $5b
    bit $8a
    nop
    nop
    lda $c0,x
    sta $4f
    lda $d0,x
    sta $4e
    lda ($96),y
    cpy #64
    bcs ceiling_color
    eor $f7
ceiling_color:
    sta $49
    sta $42
    dey
    jmp texture_line
texture_line:
    ldx wall_scan_rows,y
    lda $a0,x
    sta $4e
    lda $b0,x
    sta $4f
    tya
    eor $ed
    cmp #4
    lda #0
    sbc #0
    sta $5e
    lda $c0,x
    sta $4f
    lda $d0,x
    sta $4e
    lda texture,y
    and $9a
    sta $48
    lda $f488,x
    and $8a
    sta $5c
    sta $42
    dey
    bpl picture
    lda #0
    sta $4d
    sta $4e
    sta $4f
    sta $5b
    sta $5c
    lda $ea
    beq gun_floor
    lda #$42
    bne set_gun_floor
gun_floor:
    lda #$02
set_gun_floor:
    sta $49
    jsr $f440
    jsr $f708
    lda #249
    sta $3f
    jsr $f000
    lda $f5
    sta $3f
    lda #0
    sta $5c
    sta $4d
    sta $4e
    sta $4f
    lda #2
    sta $41
    lda #32
    sta $0296
    inc $e8
    bne score_clock_ready
    inc $f8
    inc $8d
score_clock_ready:
    lda $e0
    and #65
    cmp #1
    bne no_drop
    lda $80
    cmp #156
    bcc no_drop
    lda $e0
    ora #64
    sta $e0
    lda #6
    sta $98
    lda #$28
    sta $8b
no_drop:
    lda $f7
    and #$c0
    cmp #$40
    bne no_wave
    lda $e8
    and #8
    lsr a
    lsr a
    ora #$40
    sta $f7
no_wave:
    jsr $f749
    lda $ea
    beq shot_audio
    dec $ea
shot_audio:
    lda $ec
    beq quiet
    dec $ec
    lda #249
    sta $3f
    jsr $f180
    ldx $f5
    stx $3f
    jmp enemy_turn
quiet:
    sta $59
enemy_turn:
    lda $eb
    cmp #1
    bne live
    lda $e8
    and #127
    bne live
    lda $e9
    beq live
    dec $e9
    lda #8
    sta $ea
    lda #7
    sta $55
    lda #18
    sta $57
    lda #9
    sta $59
live:
    lda $0282
    and #1
    bne controls
    jmp soft_reset
controls:
    lda $e0
    and #4
    beq check_demo
    jmp show_results
check_demo:
    lda $0280
    sta $f2
    ldx $f3
    beq health_check
    cmp #255
    bne demo_end
    bit $4c
    bpl demo_end
    lda $8d
    cmp #13
    bcs demo_end
    ldx #247
    cmp #8
    bcc demo_page
    ldx #244
    and #7
demo_page:
    ora #$f0
    sta $f1
    lda #0
    sta $f0
    stx $3f
    ldy $e8
    lda ($f0),y
    sta $f2
    lda $f5
    sta $3f
    jmp health_check
demo_end:
    jmp soft_reset
health_check:
    lda $e9
    bne occupied
    jmp show_results
occupied:
    lda $e8
    and #1
    bne walk
    lda $f2
    and #$40
    bne right
    dec $82
    jmp clamp_turn
right:
    lda $f2
    and #$80
    bne walk
    inc $82
clamp_turn:
    lda $82
    and #63
    sta $82
walk:
    lda $f2
    and #$10
    beq forward
    lda $f2
    and #$20
    bne target
    lda $82
    eor #32
    jmp velocity
forward:
    lda $82
velocity:
    tax
    lda vx,x
    sta $88
    lda vy,x
    sta $89
    lda $80
    clc
    adc $88
    sta $90
    lda $81
    sta $91
    jsr collision
    bcs move_y
    lda $90
    sta $80
move_y:
    lda $80
    sta $90
    lda $81
    clc
    adc $89
    sta $91
    jsr collision
    bcs target
    lda $91
    sta $81
target:
    jsr enemy
    lda $ef
    beq trigger
    cmp #8
    bcs trigger
    lda $e8
    and #3
    bne trigger
    inc $ef
    dec $94
trigger:
    lda $f3
    beq live_fire
    lda $f2
    and #1
    bne release
    beq fire_down
live_fire:
    bit $4c
    bmi release
fire_down:
    lda $83
    bne update
    inc $83
    lda $89
    beq shot
    cmp #2
    beq flip_exit
    lda $ef
    bne update
    inc $ef
    lda #$18
    sta $8b
    dec $94
    jmp update
flip_exit:
    lda $e0
    ora #4
    sta $e0
    bne update
shot:
    lda #244
    sta $3f
    jsr $f500
    lda $f5
    sta $3f
    jmp update
release:
    lda #0
    sta $83
update:
    jsr camera
wait:
    lda $95
    lsr a
    bcs wait_timer
    lda #241
    sta $3f
    jsr $f400
    lda $f5
    sta $3f
wait_timer:
    lda $0284
    bne wait_timer
    sta $42
    sta $42
    sta $42
    jmp frame

show_results:
    lda $e0
    and #32
    tax
    lda #243
    ldy $e9
    bne results_status_ready
    lda #245
results_status_ready:
    cpx #0
    beq results_switch_bank
    clc
    adc #3
results_switch_bank:
    sta $3f
    jsr $f6c0
    ldx $e9
    beq retry_game_jump
    lda #250
    sta $3f
    jsr $f6c0
    jmp soft_reset
retry_game_jump:
    jmp retry_game

enemy:
    lda #0
    sta $e7
    sta $eb
    sta $89
    sta $9e
    lda #9
    sta $e6
    lda $82
    cmp #12
    bcc east_view
    cmp #44
    bcc opened_view
    cmp #54
    bcc stair_view
    cmp #60
    bcc opened_view
east_view:
    lda $80
    cmp #119
    bcc opened_view
    ldx $ef
    cpx #8
    bcs beyond_door
    inc $89
    rts
beyond_door:
opened_view:
    jmp guard_view
stair_view:
    jmp armor_sprite
show_object:
    lda #255
    sta $e7
    rts

collision:
    lda $ef
    cmp #8
    bcs check_cell
    lda $90
    cmp #144
    bcs solid
check_cell:
    jsr locate
    bcs solid
    ldx #3
pillar_collision:
    lda $90
    cmp pillar_left,x
    bcc next_pillar
    cmp pillar_right,x
    bcs next_pillar
    lda $91
    cmp pillar_top,x
    bcc next_pillar
    cmp pillar_bottom,x
    bcc solid
next_pillar:
    dex
    bpl pillar_collision
    clc
    rts
solid:
    sec
    rts

camera:
    lda $95
    cmp #2
    bne new_camera
    jmp $f4e0
new_camera:
    lda $80
    sta $90
    lda $81
    sta $91
    jsr locate
    lda $84
    cmp $92
    bne redraw
    lda $82
    cmp $94
    bne redraw
    rts
redraw:
    lda $84
    sta $92
    lda $82
    sta $94
    tay
    ldx $f400,y
    and #3
    tay
    lda cell_offset,y
    clc
    adc $84
bank_cell:
    cmp #48
    bcc select_view
    sbc #48
    inx
    bne bank_cell
select_view:
    stx $3f
    stx $8e
    tax
    lda $f000,x
    sta $86
    lda high_view,x
    sta $87
    ldy #36
    lda ($86),y
    sta $e1
    iny
    lda ($86),y
    sta $e3
    ora $e1
    sta $99
    lda $e1
    sta $e2
    iny
    lda ($86),y
    sta $8c
    iny
    lda ($86),y
    sta $f6
    ldx $f5
    stx $3f
    ldx $80
    cpx #167
    bcc regular_palette
    sta $e2
    ora $99
    sta $99
    lda #$40
    sta $f6
    bne indoor_palette
regular_palette:
    ldx #0
    stx $f6
    tax
    beq indoor_palette
    lda #$80
    sta $f6
indoor_palette:
    ldx #0
    lda $99
    beq palette_offset
    ldx #$80
palette_offset:
    stx $f4
    lda #2
    sta $95
    rts
carpet_rows:
    lda $99
    beq dry
    ldx #2
    stx $91
    ldy #15
pool_group:
    lda $e1,x
    eor #255
    pha
    and #15
    sta $9a
    pla
    lsr a
    lsr a
    lsr a
    lsr a
    sta $9b
    lda group_rows,x
    sta $9c
water_row:
    ldx $9a
    lda pf1,x
    ora $a0,y
    sta $a0,y
    lda pf2,x
    ora $b0,y
    sta $b0,y
    ldx $9b
    lda pf2,x
    ora $c0,y
    sta $c0,y
    lda pf1,x
    ora $d0,y
    sta $d0,y
    dey
    dec $9c
    bne water_row
    ldx $91
    dex
    stx $91
    bpl pool_group
dry:
    jmp door_rows

guard_view:
    lda $ef
    cmp #8
    bcs guard_room
    jmp panel_view
guard_room:
    ldx #1
    lda $80
    cmp #174
    bcc actor_kind
    ldx #8
actor_kind:
    lda $81
    cmp #122
    bcc save_actor
    lda $80
    cmp #216
    bcc save_actor
    ldx #16
    lda $e0
    and #16
    beq save_actor
    lda $81
    cmp #137
    bcc save_actor
    lda #2
    sta $89
    jmp panel_sprite
early_no_guard:
    rts
save_actor:
    stx $9a

    lda $8c
    and #15
    beq early_no_guard
    sta $e6
    lda $8c
    and #$c0
    beq guard_far
    bmi guard_near
    lda #5
    bne guard_size
guard_near:
    lda #7
    bne guard_size
guard_far:
    lda #0
guard_size:
    sta $e4
    cpx #1
    bne scale_done
    bit $e0
    bmi survivor
    lda #2
    sta $e4
    bne scale_done
survivor:
    lda $9d
    cmp #12
    bcs approaching
    inc $e6
    inc $e6
    bne advance_guard
approaching:
    cmp #24
    bcs near_guard
    inc $e6
near_guard:
    cmp #32
    bcs close_guard
advance_guard:
    inc $9d
    bne scale_done
close_guard:
    lda #7
    sta $e4
scale_done:
    txa
    and $e0
    beq live_pose
    lda #$78
    ldy $ec
    cpy #4
    bcc fallen
    lda #40
fallen:
    sta $9e
    lda #$ff
    sta $9f
    ldy $ec
    lda #$36
    cpy #4
    bcc corpse_ink
    lda #$4e
corpse_ink:
    sta $e5
    jmp show_object
live_pose:
    lda $e8
    and #8
    beq stride_ready
    lda #128
    sta $9e
stride_ready:
    cpx #1
    beq enemy_pose_ready
    lda $93
    bne attack_pose
    lda $e8
    and #63
    cmp #50
    bcc enemy_pose_ready
attack_pose:
    lda #40
    sta $9e
    lda #$ff
    bne set_enemy_pose
enemy_pose_ready:
    lda #$f2
    bit $9e
    bpl set_enemy_pose
    lda #$f3
set_enemy_pose:
    sta $9f
    lda $ea
    beq cool_guard
    lda #$3e
    bne guard_color
cool_guard:
    lda $9a
    cmp #1
    bne monster_color
    lda #$3c
    bne guard_color
monster_color:
    lda $e8
    and #63
    cmp #50
    lda #$46
    bcc guard_color
    lda #$2e
guard_color:
    sta $e5
    lda $9a
    sta $eb
    jmp show_object
panel_view:
    lda $80
    cmp #109
    bcs no_guard
    lda $82
    cmp #6
    bcc panels_show
    cmp #62
    bcc no_guard
panels_show:
    jmp panel_sprite
no_guard:
    rts
locate:
    lda $91
    lsr a
    lsr a
    lsr a
    tay
    cpy #24
    bcs blocked
    lda $90
    lsr a
    lsr a
    lsr a
    sec
    sbc first_column,y
    bcc blocked
    cmp row_count,y
    bcs blocked
    adc first_index_lo,y
    sta $84
    clc
blocked:
    rts


panel_sprite:
    lda #$f2
    sta $9f
    lda #$80
    sta $9e
    lda $e8
    and #16
    beq panel_blue
    lda #$ca
    bne panel_lamp
panel_blue:
    lda #$8a
panel_lamp:
    sta $e5
    lda #6
    ldx $89
    cpx #2
    bne panel_copies
    lda #$2e
    sta $e5
    lda #5
panel_copies:
    sta $e4
    jmp show_object
armor_sprite:
    lda $e0
    and #2
    bne no_armor
    lda $80
    cmp #51
    bcc no_armor
    cmp #84
    bcs no_armor
    lda $81
    cmp #49
    bcs armor_visible
    lda $e0
    ora #2
    sta $e0
    lda #5
    sta $e9
    lda #$28
    sta $8b
no_armor:
    rts
armor_visible:
    lda #$f3
    sta $9f
    lda #$c8
    sta $e5
    lda #5
    sta $e4
    jmp show_object


finish_view:
    ldx $8e
    stx $3f
    ldy #0
    ldx #0
load_wall_row:
    lda ($86),y
    sta $a0,x
    iny
    lda ($86),y
    sta $b0,x
    iny
    lda ($86),y
    sta $c0,x
    iny
    lda ($86),y
    sta $d0,x
    iny
    inx
    cpx #9
    bne load_wall_row
    ldx #3
copy_floor:
    lda $a4,x
    sta $ac,x
    lda $b4,x
    sta $bc,x
    lda $c4,x
    sta $cc,x
    lda $d4,x
    sta $dc,x
    dex
    bpl copy_floor
    ldy #40
    lda ($86),y
    sta $85
    lda #249
    sta $3f
    jsr $f790
    stx $f5
    stx $3f
    jsr carpet_rows
    jmp $f4a0
door_rows:
    lda $89
    beq door_done
    ldx #6
shutter:
    lda $b0,x
    ora door_trim,x
    sta $b0,x
    lda $c0,x
    ora door_trim,x
    sta $c0,x
    dex
    bmi door_done
    cpx $ef
    bcs shutter
door_done:
    rts

"""

# Original eight-bit silhouettes, ordered from the bottom of the screen upward.
ENEMY = bytes.fromhex('66 66 66 24 3c 3c 3c 7e ff db db ff 7e 3c 3c 7e 5a 7e 7e 00')
# Forward is +x. The armor stair is on the player's left; the courtyard is
# on the right. The forward passage bends right before the combat bulkhead.
OUTLINE = [
    (1.0,.45),(1.5,.05),(2.7,-.4),(5.3,-.4),(6.35,-.12),(7.7,.65),
    (8.5,1.1),(9.05,1.6),(9.9,1.9),(10.6,1.9),(11.4,2.4),(14.3,2.4),
    (15.55,2.8),(15.55,5.90),(15.25,6.25),(13.7,6.25),(13.55,4.32),
    (11.4,4.22),(10.5,4.1),(9.5,4.0),(8.2,3.9),(6.,3.62),
    (4.65,3.5),(2.,3.5),(1.,3.05),
]

STAIR_TREADS = [
    (3.18,5.22,0.76,1.37),
    (3.32,5.10,0.27,0.76),
    (3.44,4.98,-0.17,0.27),
    (3.48,4.94,-0.84,-0.17),
]
LEDGE = [((left,high),(right,high)) for left,right,_,high in STAIR_TREADS]
PILLARS = [
    (4.98,0.56,5.32,0.92), (4.98,3.14,5.32,3.49),
    (7.48,0.99,7.86,1.37), (7.48,2.96,7.86,3.34),
]

# The collision outline retains the right wall. The display model replaces
# one section with a sightline into a shallow outdoor court.
COURTYARD = [(2.95,3.5),(2.55,4.16),(3.25,4.80),(4.36,4.80),
             (4.77,4.30),(4.25,3.5)]


def room_walls():
    for i,start in enumerate(OUTLINE):
        end = OUTLINE[(i+1)%len(OUTLINE)]
        if start==(4.65,3.5) and end==(2,3.5):
            yield start, COURTYARD[-1], False
            yield COURTYARD[0], end, False
        else:
            yield start,end,False
    for start,end in zip(COURTYARD,COURTYARD[1:]):
        yield start,end,3


def is_open(x, y):
    crossings = 0
    for (ax, ay), (bx, by) in zip(OUTLINE, OUTLINE[1:] + OUTLINE[:1]):
        if (ay > y) != (by > y) and x < ax + (bx-ax)*(y-ay)/(by-ay):
            crossings += 1
    return crossings % 2 == 1


def cross(a, b):
    return a[0]*b[1] - a[1]*b[0]


def delta(a, b):
    return (a[0]-b[0], a[1]-b[1])


def side(wall, point):
    a,b,_ = wall
    return cross(delta(b,a), delta(point,a))


def partition(walls, nodes):
    """Split straddling walls at build time. Each node owns one wall segment."""
    if not walls:
        return 255
    def cost(wall):
        splits = front = back = 0
        for other in walls:
            if other is wall:
                continue
            sa,sb = (side(wall,p) for p in other[:2])
            splits += sa*sb < -1e-8
            front += max(sa,sb) > 1e-8
            back += min(sa,sb) < -1e-8
        return splits*10+abs(front-back)
    wall = min(walls,key=cost)
    front,back = [],[]
    for other in walls:
        if other is wall:
            continue
        a,b,ledge = other
        sa,sb = side(wall,a), side(wall,b)
        if sa*sb < -1e-8:
            t = sa/(sa-sb)
            point = tuple(a[i]+t*(b[i]-a[i]) for i in range(2))
            (front if sa>0 else back).append((a,point,ledge))
            (front if sb>0 else back).append((point,b,ledge))
        else:
            (front if sa+sb>=-1e-8 else back).append(other)
    index = len(nodes)
    nodes.append(None)
    nodes[index] = (wall,partition(front,nodes),partition(back,nodes))
    return index


def project(wall, pose, heading, column):
    """Generate a segment's screen-space coverage and height for one column."""
    a,b,ledge = wall
    angle = heading*pi/32
    offset = (column-7.5)*.09
    dx,dy = cos(angle),sin(angle)
    direction = (dx-offset*dy,dy+offset*dx)
    segment = delta(b,a)
    divisor = cross(direction,segment)
    if abs(divisor)<1e-8:
        return 0
    relative = delta(a,pose)
    distance = cross(relative,segment)/divisor
    fraction = cross(relative,direction)/divisor
    if distance<=.05 or not -1e-8<=fraction<=1+1e-8:
        return 0
    hit_x = a[0]+fraction*segment[0]
    hit_y = a[1]+fraction*segment[1]
    eye = sector_floor(*pose)+1.0
    floor = sector_floor(hit_x,hit_y)
    ceiling = 2.68 if ledge == 2 else 1.05 if ledge == 3 else 2.1 if ledge == 4 else 2.2
    return (extent((ceiling-eye)*9/distance), extent((eye-floor)*9/distance),distance)


def sector_floor(x, y):
    if x >= 11.5 and y < 4.25 and is_slime(x,y):
        return -.46
    for i,(left,right,top,bottom) in enumerate(STAIR_TREADS):
        if left <= x <= right and top <= y <= bottom:
            return .12*(i+1)
    if 4.31 <= x < 7.7 and 1.5 <= y <= 3.5:
        return -.32
    return 0


def extent(projected):
    # Quantize independently on either side of the horizon. Preserve the
    # finest bands there, where distant walls and small elevation steps land.
    return sum(projected >= edge for edge in (.35,1.5,3,5.5))


def clipped_leaf_walls(walls, left, right):
    for start,end,material in walls:
        if abs(start[0]-end[0]) < 1e-8:
            if left <= start[0] < right:
                yield start,end,material
            continue
        t0,t1 = sorted(((left-start[0])/(end[0]-start[0]),
                        (right-start[0])/(end[0]-start[0])))
        low,high = max(0,t0),min(1,t1)
        if high-low > 1e-8:
            def point(t):
                return tuple(start[i]+t*(end[i]-start[i]) for i in range(2))
            yield point(low),point(high),material


def project_leaf(leaf, pose, heading):
    nodes = leaf
    def visit(index):
        if index == 255:
            return
        wall, front, back = nodes[index]
        if side(wall,pose) < 0:
            front,back = back,front
        yield from visit(front)
        yield wall
        yield from visit(back)
    ordered = tuple(wall for wall in visit(0) if wall[2] != 1)
    hits = []
    for strip in range(32):
        for wall in ordered:
            edges = project(wall,pose,heading,strip*.5-.25)
            if edges:
                a,b,material = wall
                dark_side = material != 3 and abs(b[1]-a[1]) < abs(b[0]-a[0])
                hits.append((*edges[:2],dark_side,edges[2]))
                break
        else:
            hits.append(0)
    return hits


def window_distance(pose, heading, column):
    angle = heading*pi/32
    offset = (column-7.5)*.09
    forward = cos(angle)-offset*sin(angle)
    across = sin(angle)+offset*cos(angle)
    if across <= .15 or pose[1] >= 3.5:
        return None
    distance = (3.5-pose[1])/across
    hit = pose[0]+distance*forward
    if 2.95 < hit < 4.25:
        return distance
    return None


def wall_rows(leaves, pose, heading):
    # Preserve the runtime BSP's near/middle/far leaf order at this pose.
    x = pose[0]
    order = (0, 1, 2) if x < 5 else (1, 0, 2) if x < 8.5 else (2, 1, 0)
    candidates = [project_leaf(leaves[i], pose, heading) for i in order]
    bounds = [next((edges for edges in strip if edges), (0,0,False,100))
              for strip in zip(*candidates)]
    # Keep full silhouettes on the main scanlines. On alternating upper
    # scanlines, omit the side faces to dither them against the background.
    # Three upper steps, two shadow masks and four lower steps.
    bands = [(0,0,False),(0,2,False),(0,3,False),(0,3,True),
             (1,0,False),(1,1,False),(1,2,False),(1,3,False),(0,2,True)]
    aperture = [window_distance(pose,heading,c*.5-.25) for c in range(32)]
    # Span only the top of a portal. The opening exposes the next BSP
    # leaf, and nearer solid faces occlude both the jambs and lintel.
    a=heading*pi/32
    portal=[None]*32
    for c in range(32):
        slope=(c-15.5)*.045
        dx,dy=cos(a)-slope*sin(a),sin(a)+slope*cos(a)
        for axis,plane,lo,hi in ((0,8.55,1.1,3.88),(0,11.25,2.4,4.22),(1,4.36,13.55,15.55)):
            ray=(dx,dy)[axis]
            if abs(ray)<.001:
                continue
            dist=(plane-pose[axis])/ray
            across=pose[1-axis]+dist*(dy,dx)[axis]
            if .08<dist<min(4.2,bounds[c][3]) and lo<=across<=hi:
                portal[c]=(min(across-lo,hi-across)<.16,extent(7/dist))
                break
    def occupied(column, edge, row, shade):
        arch=portal[column]
        if arch:
            post,opening=arch
            if post and row<min(4,opening+1):
                return not shade
            if not edge and row>=max(2,opening):
                return True
        bounds_here = bounds[column]
        if bounds_here[edge] > row and not (shade and (bounds_here[2] or bounds_here[0]<=2)):
            return True
        distance = aperture[column]
        if distance is None or distance < .05:
            return False
        # The opening retains its sill and lintel in front of the courtyard.
        frame_start = max(2,extent((7 if edge else 9)/distance))
        return row >= min(3,frame_start)

    # Pack in reflected PF1/PF2 playback order.
    pixels=bytearray(sum(occupied(start+bit,edge,row,shade) << (7-bit if start in (0,16) else bit)
                     for bit in range(8)) for edge,row,shade in bands for start in range(0,32,8))
    if x>=10.5 and pose[1]<4.25:
        # The crossing trades two wall stipple rows for two extra floor
        # samples. Every bit uses the same tread test as damage detection.
        for index,(slot,depth) in enumerate(zip((4,5,6,7,8,3),(3.25,2.7,2.08,1.63,1.12,.71))):
            pixels[slot*4:slot*4+4]=bytes(4)
            for c in range(32):
                slope=(c-15.5)*.045
                u=x+depth*(cos(a)-slope*sin(a))
                v=pose[1]+depth*(sin(a)+slope*cos(a))
                if index<2:
                    solid=bounds[c][1]>index
                else:
                    solid=not is_slime(u,v) and is_open(u,v)
                if solid:
                    bit=7-c%8 if c//8 in (0,2) else c%8
                    pixels[slot*4+c//8] |= 1<<bit
    return pixels


def guard_position(pose, heading, walls):
    if pose[0]>=13.5 and pose[1]>=4.25:
        target=(14.875,5.72)
    else:
        target=(14.40,3.83) if pose[0]>=10.75 else (10.78,3.56)
    angle = heading*pi/32
    dx,dy = cos(angle),sin(angle)
    rx,ry = delta(target,pose)
    depth = rx*dx+ry*dy
    lateral = ry*dx-rx*dy
    if depth <= .32 or abs(lateral) > depth*.69:
        return 0
    for wall in walls:
        a,b,material = wall
        if material in (1,4):
            continue
        v = delta(b,a)
        divisor = cross((rx,ry),v)
        if abs(divisor) < 1e-8:
            continue
        q = delta(a,pose)
        hit = cross(q,v)/divisor
        along = cross(q,(rx,ry))/divisor
        if 1e-5 < hit < .99999 and -1e-5 <= along <= 1.00001:
            return 0
    size = 0 if depth>3.6 else 1 if depth>1.65 else 2
    half_width = (4,8,16)[size]
    left = 80 + (lateral/depth)*(64/.72)-half_width
    delay = max(5,min(13,round((left-79)/15)+9))
    fine = max(0,min(3,round((left-(79+15*(delay-9)))/4)+2))
    return delay | (fine<<4) | (size<<6)


# The same treads define the visible path and the safe floor test.
SLIME_EDGE = 11.5
LANDING_EDGE = 14.25
PATH_TOP = (101,104,97,90,95,102)
PATH_WIDTH = 15


def is_slime(x,y):
    index = int((x-SLIME_EDGE)*2)
    return (SLIME_EDGE<=x<LANDING_EDGE and is_open(x,y)
            and not PATH_TOP[index] <= y*16+52 < PATH_TOP[index]+PATH_WIDTH)


def slime_masks(pose, heading):
    angle = heading*pi/32
    dx,dy = cos(angle),sin(angle)
    for distance in (3.45,2.20,1.28):
        mask = 0
        for column,bit in enumerate((1,2,4,8,128,64,32,16)):
            offset = (column-3.5)*.18
            x=pose[0]+distance*(dx-offset*dy)
            y=pose[1]+distance*(dy+offset*dx)
            if is_slime(x,y):
                mask |= bit
        yield mask


def hazard_code(assembler):
    routine = (
        'lda $e8','and #31','bne done',
        'lda $80','cmp #184','bcc done','cmp #228','bcs done',
        'sec','sbc #184','lsr a','lsr a','lsr a','tax',
        'lda $81','sec','sbc $f77a,x','cmp #15','bcc done',
        'lda $e9','beq done','dec $e9','lda #8','sta $ea',
        'done:','jmp $f780',
    )
    labels={}
    for resolving in (False,True):
        code=bytearray()
        address=0xF749
        for line in routine:
            if line.endswith(':'):
                labels[line[:-1]]=address
                continue
            parts=line.split()
            if parts[0] in ('bcc','bcs','bne','beq'):
                line=f'{parts[0]} ${labels.get(parts[1],address):04x}'
            instruction=assembler.assemble(line,address)
            code.extend(instruction)
            address+=len(instruction)
    assert len(code)<=0x31
    return code


def carpet_masks(pose, heading):
    """Sample the carpeted floor and stair treads in three depth bands."""
    angle = heading*pi/32
    dx, dy = cos(angle), sin(angle)
    if 44 <= heading < 54 and 3.0 <= pose[0] <= 5.5:
        regions = (
            (1.13, 3.48, 4.94, -0.84, -0.17),
            (1.05, 3.32, 5.10, -0.17, 0.76),
            (0.98, 3.18, 5.22, 0.76, 1.37),
        )
    else:
        regions = (
            (1.4, 5.24, 7.70, 1.32, 3.68),
            (1.23, 4.96, 5.24, 1.50, 3.50),
            (1.10, 4.65, 4.96, 1.50, 3.50),
            (1.02, 4.31, 4.65, 1.50, 3.50),
        )
    for band in (1,2):
        mask = 0
        for column, bit in enumerate((1,2,4,8,128,64,32,16)):
            offset = (column-3.5)*.18
            for height, left, right, top, bottom in regions:
                distance = 15*height/(2.35+4*band)
                x = pose[0]+distance*(dx-offset*dy)
                y = pose[1]+distance*(dy+offset*dx)
                if left <= x < right and top <= y < bottom:
                    mask |= bit
                    break
        yield mask


def orb_routine(assembler, start, lines):
    labels = {}
    for resolving in (False, True):
        code = bytearray()
        address = start
        for line in lines.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.endswith(':'):
                labels[line[:-1]] = address
                continue
            parts = line.split()
            if parts[0] in ('bcc','bcs','beq','bne','bmi','bpl','jmp','jsr') and parts[1].isidentifier():
                target = labels.get(parts[1],address)
                if resolving and parts[0] not in ('jmp','jsr'):
                    assert -128 <= target-address-2 <= 127,line
                line = f'{parts[0]} ${target:04x}'
            instruction = assembler.assemble(line,address)
            code.extend(instruction)
            address += len(instruction)
    return code


ORB_PROJECT = """
    ldy #8
    lda #255
    sta $ed
    lda $93
    cmp #235
    bcs south_orb
    lda $82
    clc
    adc #8
    and #63
    cmp #18
    bcs hide
    lda $93
    sec
    sbc $80
    cmp #72
    bcs hide
    tax
    lsr a
    lsr a
    adc #55
    sta $ed
    cpx #29
    bcs track_enemy
    lda $8f
    sec
    sbc $81
    clc
    adc #16
    cmp #32
    bcs obscure
    lsr a
    lsr a
    adc #5
    cpx #14
    bcc orb_x
    adc $e6
    lsr a
orb_x:
    tay
hide:
    rts
track_enemy:
    ldy $e6
    rts
obscure:
    lda #255
    sta $ed
    rts
south_orb:
    lda $82
    sec
    sbc #8
    cmp #18
    bcs hide
    lda $8f
    sec
    sbc $81
    bcc hide
    lsr a
    adc #54
    sta $ed
    bne track_enemy
"""


# The shot stores world X, world Y and signed Y drift. It leaves the ledge
# toward the player's position at launch, then continues on that heading.
ORB_TICK = """
    lda $93
    cmp #235
    bcs end
    cmp #0
    bne fly
    lda $e8
    and #63
    bne end
    lda $80
    cmp #177
    bcc end
    cmp #224
    bcs end
    lda $e0
    and #8
    bne end
    lda #230
    sta $93
    lda #113
    sta $8f
    lda $81
    cmp #113
    bcc sound_orb
    inc $93
sound_orb:
    lda #8
    sta $56
    sta $58
    lda #5
    sta $5a
    rts
fly:
    dec $93
    dec $93
    lda $e8
    and #3
    bne orb_range
    lda $93
    and #1
    beq orb_north
    inc $8f
    bne orb_range
orb_north:
    dec $8f
orb_range:
    lda $93
    cmp #163
    bcc expire
    sec
    sbc $80
    clc
    adc #5
    cmp #11
    bcs end
    lda $8f
    sec
    sbc $81
    clc
    adc #5
    cmp #11
    bcs end
    lda $e9
    beq expire
    dec $e9
    lda #10
    sta $ea
expire:
    lda #0
    sta $5a
    sta $93
end:
    rts
"""


SCORE_TICK = """
    jsr $f480
    jsr $f730
    sty $ee
    ; TIA channel 1 is the lead except during the fireball launch.
    lda $93
    cmp #235
    bcc old_launch
    lda $8f
    cmp #138
    bcs drums
    bcc lead
old_launch:
    cmp #224
    bcs drums
lead:
    lda $8d
    and #3
    tay
    lda $f6e0,y
    sta $8a
    lda $e8
    lsr a
    lsr a
    ora $8a
    tax
    lda $8d
    and #4
    bne second
    lda $f000,x
    jmp tone
second:
    lda $f100,x
tone:
    tax
    lda $f640,x
    sta $58
    lda $f660,x
    sta $56
    lda $e8
    and #3
    ora $f680,x
    tax
    lda $f630,x
    sta $5a
drums:
    ; Shot, hit, and enemy-attack voices retain channel 0.
    lda $ec
    ora $ea
    bne end
    lda $8b
    beq percussion
    jsr $f3c0
    rts
percussion:
    jsr $f3e0
    bcs end
    jsr $f300
end:
    rts
"""


LAST_ROOM = """
    lda $f8
    and #3
    sta $f8
    lda $80
    cmp #216
    bcc settle
    lda $81
    cmp #122
    bcc settle
    lda $e8
    lsr a
    lsr a
    lsr a
    and #15
    tax
    lda $f6e4,x
    ora $f8
    sta $f8
    lda $93
    bne settle
    lda $e0
    and #16
    bne settle
    lda $e8
    and #63
    cmp #2
    bcs settle
    lda #238
    sta $93
    lda #143
    sta $8f
    lda #8
    sta $56
    sta $58
    lda #5
    sta $5a
    rts
settle:
    lda $93
    cmp #235
    bcc nothing
advance:
    dec $8f
    dec $8f
    lda $8f
    cmp #120
    bcc spent
    sec
    sbc $81
    clc
    adc #5
    cmp #11
    bcs nothing
    lda $80
    sec
    sbc #238
    clc
    adc #7
    cmp #15
    bcs nothing
    lda $e9
    beq spent
    dec $e9
    lda #10
    sta $ea
spent:
    lda #0
    sta $93
nothing:
    rts
"""


INTERACTION_AUDIO = """
    ldx $8b
    dec $8b
    txa
    and #15
    bne interaction_note
    sta $59
    sta $8b
    rts
interaction_note:
    cpx #$20
    bcs interaction_pitch
    eor #15
interaction_pitch:
    sta $57
    lda #4
    sta $55
    lda #6
    sta $59
    rts
"""


def score_bank(assembler):
    driver = orb_routine(assembler, 0xF400, '\n'.join(
        line for line in SCORE_TICK.splitlines() if not line.lstrip().startswith(';')))
    # Breach Current III. Each group is one beat, each step four frames.
    # Lowercase = muted, uppercase = open, dot = choke, dash = tie.
    riffs = [
        "eeeG -ee. B-ee XBA- eeGe .eB- --AA G-ee",
        "eeeG -ee. B-ee XBA- G-eG eAe. D--B AAG-",
        "gggG -gg. B-gg XBA- ggGg .gB- --AA G-gg",
        "aaaC -aa. E-aa DCCA b.bb b.bb XAB- ....",
        "D--- d.dd A-G- d.dd C--- c.cc G-E- c.cc",
        "B--- b.bb G-E- b.bb A--- XB-- D-BA G-ee",
        "eeeG -ee. B-ee XBA- eeGe .eB- --AA G-ee",
        "eeeG -ee. B-ee XBA- D--B AAG- e... ....",
        "e.ee .ee. G-A- e.ee .eeG -eA- X-B- e...",
        "e.ee .ee. G-A- e.ee .eeG -eA- D-C- B-A-",
        "c.cc .cc. E-G- c.cc .ccE -cG- A-G- E...",
        "b.bb .bb. D-G- b.bb X-B- A-G- bbbb ....",
        "D--- --BA G--A B--- C--- --AG E--G A---",
        "B--- --AG E--G A--- X--- B--- D-BA G-ee",
        "eeeG -ee. B-ee XBA- eeGe .eB- --AA G-ee",
        "eeeG -ee. B-ee XBA- D-B- A-G- XBee ....",
    ]
    grooves = [
        "K.hK S.h. KKh. S.hK", "K.hK S.K. K.hK SSh.",
        "K..h h.K. S..h K.h.", "K.K. S.hK K.S. Sttt",
        "KK.h S.KK .Kh. S.K.", "K..K S.KK .K.K SStt",
        "K..h h.K. S..h K.K.", "K.KK S.K. K.S. Sstt",
    ]
    def grid(rows, width):
        rows = [r.replace(" ", "") for r in rows]
        assert all(len(r)==width for r in rows)
        return "".join(rows)
    drums = grid([grooves[i] for i in (0,1,0,3,2,2,0,7,4,4,4,5,6,6,1,7)],16)
    tones = dict(e=(6,11), g=(6,9), a=(6,8), b=(6,7), c=(6,6), d=(6,5),
                 E=(12,31), G=(12,26), A=(12,23), X=(12,21), B=(12,20),
                 C=(12,19), D=(12,17))
    notes = []
    for n in grid(riffs,32):
        if n not in ".-":
            control, pitch = tones[n]
        env = 0 if n=="." else 3 if n=="-" else 2 if n.isupper() else 1
        notes.append((control<<8) | (pitch<<3) | env)
    kit = {
        ".": [], "K": [(14,4),(22,3),(29,3),(31,2),(31,1)],
        "S": [(7,4),(9,3),(12,3),(14,2),(18,2),(22,1)],
        "s": [(9,2),(12,2),(16,1)], "h": [(6,1),(9,1)],
        "t": [(17,3),(20,3),(25,2),(30,1)],
    }
    keys=list(dict.fromkeys(notes))
    assert len(keys)<=32 and len(notes)==512
    index=bytes(keys.index(note) for note in notes)
    beat=orb_routine(assembler,0xf300,"""
    lda $8d
    and #7
    tay
    lda $f330,y
    sta $8a
    lda $e8
    lsr a
    lsr a
    lsr a
    ora $8a
    tax
    lda $e8
    and #7
    ora $f500,x
    tax
    lda #8
    sta $55
    lda $f600,x
    sta $57
    lda $f200,x
    sta $59
    rts
    """)
    assert len(beat)<=48
    hits=[pair for drum in kit.values() for pair in drum+[(0,0)]*(8-len(drum))]
    projector=orb_routine(assembler,0xF730,ORB_PROJECT)
    room=orb_routine(assembler,0xF480,LAST_ROOM)
    assert len(projector)<=0x70 and len(room)<=0x80 and len(driver)<=0x80, (len(projector),len(room))
    bank=bytearray(2048)
    bank[:512]=index
    bank[0x200:0x230]=bytes(vol for pitch,vol in hits)
    bank[0x300:0x300+len(beat)]=beat
    bank[0x330:0x338]=bytes(range(0,256,32))
    program = bytearray(1024)
    for offset,data in (
        (0x000,driver),(0x100,bytes(list(kit).index(d)*8 for d in drums)),
        (0x200,bytes(pitch for pitch,vol in hits)),
        (0x230,bytes([0]*4+[5,3,1,0,4,4,3,3,3,3,2,2])),
        (0x240,bytes((n>>3)&31 for n in keys)),
        (0x260,bytes(n>>8 for n in keys)),
        (0x280,bytes((n&3)*4 for n in keys)),
        (0x2e0,bytes((0,64,128,192))),
        (0x2e4,bytes((128,128,0,128,128,128,128,0,0,128,128,128,0,128,128,128))),
        # Enemy flags are interleaved with the armor and exit flags.
        (0x2b8,bytes(sum(mask for flag,mask in ((1,192),(8,24),(16,3))
                         if flags & flag) for flags in range(32))),
        (0x3c0,bytes(0x08 if y in (0,15) else 0xc8 for y in range(16))),
        (0x3e0,bytes(0x08 if y in (0,15) else 0x04 if y in (1,14)
                     else 0x36 for y in range(16))),
        (0x300,bytes(255 if y in (0,15) else 0 for y in range(16))),
        (0x310,bytes(255 if 5<=y<=10 else 0 for y in range(16))),
        (0x320,bytes.fromhex('00 18 3c 7e 66 7e 5a 7e 7e 42 7e 3c 18 00 00 00')),
        (0x330,projector),(0x080,room),
        (0x3a0,bytes.fromhex("00 18 3c 7e 66 5a 5a 7e 66 42 7e 3c 18 00 00 00")),
        (0x3d0,bytes.fromhex("00 18 3c 7e 66 7e 7e 44 7e 66 7e 3c 18 00 00 00")),
        (0x3f0,bytes.fromhex("00 18 3c 7e 66 42 66 7e 66 66 7e 3c 18 00 00 00")),
    ):
        program[offset:offset+len(data)] = data
    bank[0x400:]=program
    return bank


# The two TIA player latches allow six adjacent eight-pixel copies.
# Centered 48-pixel timing follows the Staugas score technique.
# https://bumbershootsoft.wordpress.com/2018/09/24/atari-2600-a-48px-kernel/
TITLE = """
    lda #0
    sta $49
    sta $4a
    lda #1
    sta $65
    sta $66
title_frame:
    inc $84
    bne title_clock_ready
    inc $85
title_clock_ready:
    lda #2
    sta $41
    sta $40
    sta $42
    sta $42
    sta $42
    lda #0
    sta $40
    sta $42
    lda #3
    sta $44
    sta $45
    lda #$9c
    sta $46
    sta $47
    sta $6b
    lda #$80
    sta $60
    lda #$90
    sta $61
    bit $81
    nop
    sta $50
    sta $51
    sta $42
    sta $6a
    ldx #34
title_blank:
    sta $42
    dex
    bne title_blank
    ldx #191
    sta $42
    sta $41
title_line:
    lda $f000,x
    sta $4d
    lda $f100,x
    sta $4e
    lda $f200,x
    sta $4f
    lda $f600,x
    sta $48
    nop
    nop
    lda $f300,x
    sta $4d
    lda $f400,x
    sta $4e
    lda $f500,x
    sta $4f
    sta $42
    dex
    cpx #79
    bne title_line
    lda #0
    sta $4d
    sta $4e
    sta $4f
    lda #40
    sta $83
    ldy #78
    sty $82
title_text:
    lda $f000,y
    sta $42
    sta $5b
    lda $f100,y
    sta $5c
    lda $f200,y
    sta $5b
    lda $f300,y
    sta $81
    ldx $f400,y
    lda $f500,y
    ldy $81
    bit $81
    nop
    nop
    sty $5c
    stx $5b
    sta $5c
    sta $5b
    dec $82
    ldy $82
    cpy $83
    bne title_text
    tya
    bmi title_text_done
    sta $42
    cpy #40
    bne title_year_ink
    lda $84
    and #32
    beq title_prompt_amber
    lda #0
    beq title_prompt_ink
title_prompt_amber:
    lda #$2c
title_prompt_ink:
    ldx #17
    bne title_set_ink
title_year_ink:
    lda #$9c
    ldx #255
title_set_ink:
    sta $46
    sta $47
    stx $83
    dec $82
    ldy $82
    bne title_text
title_text_done:
    lda #2
    sta $41
    sta $42
    ldx #23
title_overscan:
    sta $42
    dex
    bne title_overscan
    bit $4c
    bmi title_released
    inc $80
    jmp title_keep_waiting
title_released:
    lda $80
    bne title_start_game
    lda $85
    cmp #2
    bcc title_keep_waiting
    inc $f3
    bne title_start_game
title_keep_waiting:
    ldx #6
title_idle:
    sta $42
    dex
    bne title_idle
    jmp title_frame
title_start_game:
    lda #0
    sta $65
    sta $66
    sta $6b
    sta $44
    sta $82
    sta $83
    sta $84
    rts
"""

LARGE_FONT = {
    'H': (17,17,17,31,17,17,17), 'A': (14,17,17,31,17,17,17),
    'N': (17,25,21,19,17,17,17), 'G': (14,17,16,23,17,17,15),
    'R': (30,17,17,30,20,18,17), '2': (14,17,1,6,8,16,31),
    '6': (6,8,16,30,17,17,14), '0': (14,17,19,21,25,17,14),
}
# Four-pixel cells, with an integrated blank column where possible.
TEXT_FONT = {
    'A': (4,10,14,10,10), 'B': (12,10,12,10,12),
    'E': (14,8,12,8,14), 'F': (14,8,12,8,8), 'H': (10,10,14,10,10),
    'I': (14,4,4,4,14), 'L': (8,8,8,8,14), 'M': (9,15,15,9,9),
    'N': (9,13,11,9,9), 'P': (12,10,12,8,8), 'R': (12,10,12,10,10),
    'S': (6,8,4,2,12), 'T': (14,4,4,4,4), '_': (0,0,0,0,14),
    ' ': (0,0,0,0,0), '0': (4,10,10,10,4),
    '2': (12,2,4,8,14), '6': (6,8,12,10,4),
}


def title_bank(assembler):
    bank=bytearray(2048)
    def bits(value,width):
        return [(value>>bit)&1 for bit in range(width-1,-1,-1)]

    def title_row(label,font,width,row):
        line=[]
        for char in label:
            if line:
                line.append(0)
            line.extend(bits(font[char][row],width))
        padding=(40-len(line))//2
        return [0]*padding+line+[0]*(40-padding-len(line))

    def playfield(half):
        return (sum(v<<(4+i) for i,v in enumerate(half[:4])),
                sum(v<<(7-i) for i,v in enumerate(half[4:12])),
                sum(v<<i for i,v in enumerate(half[12:])))

    for y in range(112):
        if 27<=y<62:
            line=title_row('HANGAR',LARGE_FONT,5,(y-27)//5)
            color=0x38
        elif 69<=y<104:
            line=title_row('2600',LARGE_FONT,5,(y-69)//5)
            color=0x2c
        elif y in (16,17,110,111):
            line=[0]*3+[1]*34+[0]*3
            color=0x44
        else:
            line=[0]*40
            color=0
        row=191-y
        for table,value in enumerate(playfield(line[:20])+playfield(line[20:])+(color,)):
            bank[table*256+row]=value
    # Mixed-case credit with space for the descender and a five-column m.
    credit = dict(I=(7,2,2,2,2,2,7,0,0),m=(0,0,26,21,21,21,21,0,0),
                  p=(0,0,6,5,5,5,6,4,4),e=(0,0,2,5,7,4,3,0,0),
                  r=(0,0,3,2,2,2,2,0,0),i=(1,0,1,1,1,1,1,0,0),
                  s=(0,0,3,4,2,1,6,0,0),h=(4,4,6,5,5,5,5,0,0),
                  a=(0,0,6,1,7,5,7,0,0),b=(4,4,6,5,5,5,6,0,0),
                  l=(1,1,1,1,1,1,1,0,0))
    for y in range(114,132):
        row = "0".join(format(credit[c][(y-114)//2],f"0{max(credit[c]).bit_length()}b")
                       for c in "Imperishable").center(48,"0")
        assert len(row)==48
        for i in range(6):
            bank[i*256+191-y]=int(row[i*8:i*8+8],2)
    for label, start, stretch in (
        ('NEET', 134, 3),
        ('PRESS FIRE', 156, 3), ('2026', 178, 2),
    ):
        for y in range(start, start+5*stretch):
            glyph_row = (y-start)//stretch
            line = []
            for i, char in enumerate(label):
                glyph = bits(TEXT_FONT[char][glyph_row],4)
                line.extend(glyph)
                if char in 'MN':
                    line.append(0)
            assert len(line) <= 48
            padding = (48-len(line))//2
            line = [0]*padding+line+[0]*(48-padding-len(line))
            for i in range(6):
                bank[i*256+191-y] = sum(bit<<(7-j) for j,bit in enumerate(line[i*8:i*8+8]))
    code=orb_routine(assembler,0xF6C0,TITLE)
    assert len(code)<=0x140
    bank[0x6c0:0x6c0+len(code)]=code
    return bank


# Results and the route map use a common 192-line display kernel.
RESULTS = """
    lda #0
    sta $59
    sta $5a
    sta $4a
    sta $5b
    sta $5c
    sta $5e
    sta $4d
    sta $4f
    sta $49
    ldx $8d
    cpx #24
    bcs cap_time
    lda $f3d8,x
    clc
    adc $e8
    sta $80
    lda #0
    adc #0
    sta $81
    ldy $f3c0,x
time_remainder:
    lda $80
    sec
    sbc #60
    tax
    lda $81
    sbc #0
    bcc whole_seconds
    sta $81
    stx $80
    iny
    bne time_remainder
whole_seconds:
    tya
    cmp #100
    bcc save_time
cap_time:
    lda #99
save_time:
    ldx #0
    jsr $f2c0
    lda $e0
    cmp #128
    and #25
    tay
    lda $f1c0,y
    adc #0
    ldx #5
    jsr $f2c0
    lda $e0
    and #2
    lsr a
    ldx #10
    jsr $f2c0
    ldx #4
result_armor_digits:
    lda $9a,x
    and #$f0
    sta $9a,x
    dex
    bpl result_armor_digits
    lda #0
    sta $83
    sta $84
    sta $9f
    lda $e9
    beq result_enter_wait
    lda #4
    sta $55
    lda #10
    sta $59
    lda #22
    sta $57
result_enter_wait:
    lda $0284
    bne result_enter_wait
    sta $42
    sta $42
    sta $42
result_frame:
    lda #2
    sta $41
    sta $40
    sta $42
    sta $42
    sta $42
    lda #0
    sta $40
    inc $84
    ldx $84
    cpx #24
    bcs result_cadence_done
    txa
    lsr a
    eor #15
    sta $57
result_cadence_done:
    cpx #24
    bne result_blink
    lda #0
    sta $59
result_blink:
    lda $84
    and #32
    beq result_prompt_on
    lda #$79
    bne result_prompt_mask
result_prompt_on:
    lda #255
result_prompt_mask:
    sta $85
    ldx #37
result_blank:
    sta $42
    dex
    bne result_blank
    lda #0
    sta $48
    sta $41
    ldy #191
result_line:
    lda $f000,y
    sta $4d
    lda $f100,y
    sta $4e
    lda $f200,y
    sta $4f
    lda $f300,y
    sta $4d
    and #15
    tax
    lda $f400,y
    sta $4e
    lda $90,x
    ora $f500,y
    sta $4f
    dey
    lda $f600,y
    and $85
    sta $48
    sta $42
    cpy #255
    bne result_line
    lda #2
    sta $41
    lda #32
    sta $0296
    bit $4c
    bmi result_release
    lda $83
    beq result_delay
    lda #2
    sta $83
    bne result_delay
result_release:
    lda $83
    cmp #2
    beq result_done
    lda #1
    sta $83
result_delay:
    lda $0284
    bne result_delay
    sta $42
    sta $42
    sta $42
    jmp result_frame
result_done:
    ldx $e9
    bne result_return
    lda #26
    sta $0296
result_return:
    rts

result_number:
    ldy #0
result_tens:
    cmp #10
    bcc result_digit
    sbc #10
    iny
    bne result_tens
result_digit:
    sta $81
    tya
    asl a
    asl a
    sty $82
    clc
    adc $82
    tay
    lda $81
    asl a
    asl a
    clc
    adc $81
    sta $81
    sty $82
    lda #5
    sta $80
result_glyph:
    ldy $81
    lda $f0c0,y
    asl a
    asl a
    asl a
    asl a
    ldy $82
    ora $f0c0,y
    sta $90,x
    inc $81
    inc $82
    inx
    dec $80
    bne result_glyph
    rts
"""


def results_bank(assembler, game_over=False, secret=False):
    bank=bytearray(2048)
    font = dict(TEXT_FONT, G=(6,8,10,10,6), V=(10,10,10,10,4), X=(10,10,4,10,10), K=(10,12,8,12,10), O=(4,10,10,10,4),
                C=(6,8,8,8,6), U=(10,10,10,10,4),
                D=(12,10,10,10,12),
                **{'1':(4,12,4,4,14),'3':(12,2,4,2,12),
                   '4':(10,10,14,2,2),'5':(14,8,12,2,12),
                   '7':(14,2,4,4,4),'8':(4,10,4,10,4),'9':(4,10,6,2,12)})
    bank[0x300:0x3c0]=bytes([15]*192)
    heading = (('GAME',12,None,0x48), ('OVER',27,None,0x48)) if game_over else (
        ('HANGAR',12,None,0x28), ('FINISHED',27,None,0x48))
    teaser = () if game_over else (
        ('ENTERING',119,None,0x08), ('NUCLEAR',134,None,0x28), ('PLANT',148,None,0x28))
    for label, top, value, color in (*heading,
        ('TIME',49,0,0x08), ('KILLS',65,5,0x08), ('ARMOR',81,10,0x08),
        ('SECRET',97,None,0x08), *teaser, ('PRESS FIRE',172,None,0x86),
    ):
        for row in range(10):
            scan=191-top-row
            bits=[]
            for char in label:
                if char == 'M':
                    glyph, width = (17,27,21,17,17)[row//2], 5
                elif char == 'N':
                    glyph, width = font[char][row//2], 4
                elif char == ' ':
                    glyph, width = 0, 1
                else:
                    glyph, width = font[char][row//2]>>1, 3
                if bits:
                    bits.append(0)
                bits.extend((glyph>>shift)&1 for shift in range(width-1,-1,-1))
            margin = 2 if value is not None or label == 'SECRET' else (40-len(bits))//2
            assert margin+len(bits)<=40
            bits=([0]*margin+bits+[0]*40)[:40]
            for side, start in enumerate((0,20)):
                half=bits[start:start+20]
                bank[(0x300 if side else 0)+scan] |= sum(v<<(4+i) for i,v in enumerate(half[:4]))
                bank[(0x400 if side else 0x100)+scan] = sum(v<<(7-i) for i,v in enumerate(half[4:12]))
                bank[(0x500 if side else 0x200)+scan] = sum(v<<i for i,v in enumerate(half[12:]))
            if value is not None:
                bank[0x300+scan]=(bank[0x300+scan]&0xf0) | (value+row//2)
            if label == 'SECRET':
                digit = font['1' if secret else '0'][row//2]
                bank[0x500+scan] |= sum(((digit>>bit)&1)<<(7-bit) for bit in range(4))
            bank[0x600+scan]=color
    for digit in range(10):
        address = 0x0c0+5*digit
        # Right PF2 draws bit zero first, so reverse the digit rows.
        bank[address:address+5]=bytes(
            sum(((row>>bit)&1)<<(3-bit) for bit in range(4))
            for row in font[str(digit)])
    bank[0x1c0:0x1e0]=bytes((flags&25).bit_count() for flags in range(32))
    bank[0x3c0:0x3d8]=bytes(n*256//60 for n in range(24))
    bank[0x3d8:0x3f0]=bytes(n*256%60 for n in range(24))
    kernel, _, formatter = RESULTS.partition('result_number:')
    digits = orb_routine(assembler,0xF2C0,formatter)
    assert len(digits)<=64,len(digits)
    bank[0x2c0:0x2c0+len(digits)]=digits
    code=orb_routine(assembler,0xF6C0,kernel)
    assert len(code)<=0x140,len(code)
    bank[0x6c0:0x6c0+len(code)]=code
    return bank

SHOT_AND_SECRET = """
    lda $80
    cmp #64
    bcc fire_shot
    cmp #83
    bcs fire_shot
    lda $81
    cmp #49
    bcs fire_shot
    lda $82
    cmp #44
    bcc fire_shot
    cmp #54
    bcs fire_shot
    lda $e0
    and #32
    bne fire_shot
    lda $e0
    ora #32
    sta $e0
    lda #5
    sta $e9
    lda #$2e
    sta $8b
    rts
fire_shot:
    lda $98
    beq pistol
    dec $98
    lda #8
    sta $55
    lda #13
    sta $57
    lda #15
    sta $59
    lda #19
    sta $ec
    lda $eb
    beq shot_done
    lda $e6
    cmp #7
    bcc shot_done
    cmp #12
    bcs shot_done
    bcc register_hit
pistol:
    lda #8
    sta $55
    lda #4
    sta $57
    lda #12
    sta $59
    lda #5
    sta $ec
    lda $eb
    beq shot_done
    lda $e6
    cmp #8
    bcc shot_done
    cmp #11
    bcs shot_done
register_hit:
    lda $eb
    cmp #1
    bne kill
    bit $e0
    bmi kill
    lda #128
kill:
    ora $e0
    sta $e0
shot_done:
    rts
"""


def attract_inputs():
    """Active-low joystick recording, split at frame 2048 across banks 247 and 244."""
    inputs = bytearray([255]*3328)
    left, right, forward, back, fire = 64, 128, 16, 32, 1
    for start, end, mask in (
        # Look through the courtyard window and climb the armor stairs.
        (175,199,right), (215,223,right), (288,296,left), (410,434,left),
        (513,526,forward), (611,643,left), (790,814,forward), (898,918,back),
        (1073,1105,right), (1116,1128,right), (1140,1152,left),
        # Inspect the computer hall, open the shutter and engage the pair.
        (1255,1286,forward), (1320,1338,left), (1440,1458,right),
        (1622,1630,right), (1648,1657,forward), (1690,1692,fire),
        (1786,1788,fire), (1840,1842,fire),
        # Step clear of the projectile, then look down the next tread.
        (1979,1997,forward), (1999,2015,left), (2050,2052,fire),
        (2053,2059,forward), (2080,2092,left), (2140,2152,right),
        (2188,2198,forward), (2213,2229,right), (2313,2324,forward),
        # Dark passage and final switch.
        (2417,2441,right), (2468,2477,forward), (2507,2515,left),
        (2595,2597,fire), (2698,2705,forward), (2745,2747,fire),
    ):
        for frame in range(start,end):
            inputs[frame] &= 255 ^ mask
    return inputs


def wall_band(distance):
    return sum(distance >= edge for edge in (8,16,32))


WEAPON_BOB = """
    lda #4
    ldx $ec
    cpx #15
    bcs store_bob
    lda #0
    cpx #6
    bcs store_bob
    txa
    bne store_bob
    lda $f2
    and #$30
    eor #$30
    beq store_bob
    lda $e8
    lsr a
    lsr a
    and #3
store_bob:
    sta $88
    rts
"""

FLOOR_EXTENSION = """
    lda #$06
    sta $48
    ldx #8
floor_extension_line:
    sta $42
    lda $af
    sta $4e
    lda $bf
    sta $4f
    ldy #5
floor_extension_delay:
    dey
    bne floor_extension_delay
    lda $cf
    sta $4f
    lda $df
    sta $4e
    dex
    bne floor_extension_line
    lda #0
    sta $4e
    sta $4f
    rts
"""

PREPARE_VIEW = """
    lda $f6
    sta $f7
    ldx #$f1
    cmp #$80
    bne prepare_ground
    ldx #$f5
prepare_ground:
    stx $97
    lda $f4
    sta $96
    lda #1
    sta $95
    rts
"""

NEAR_FLOOR_ROWS = """
    lda $85
    and #15
    tax
    lda $f608,x
    ora $a7
    sta $af
    lda $f6f8,x
    ora $b7
    sta $bf
    lda $85
    lsr a
    lsr a
    lsr a
    lsr a
    tax
    lda $f6f8,x
    ora $c7
    sta $cf
    lda $f608,x
    ora $d7
    sta $df
    rts
"""


def near_floor_mask(pose, heading):
    angle = heading*pi/32
    dx,dy = cos(angle),sin(angle)
    mask=0
    for column,bit in enumerate((1,2,4,8,128,64,32,16)):
        offset=(column-3.5)*.18
        x=pose[0]+.75*(dx-offset*dy)
        y=pose[1]+.75*(dy+offset*dx)
        carpet=4.31 <= x < 7.7 and 1.5 <= y <= 3.5
        if is_open(x,y) and not is_slime(x,y) and not carpet:
            mask |= bit
    return mask


def dashboard(assembler):
    """Bank 249 owns the weapon, meters and shot envelope. $98 counts shells."""
    bank=bytearray(2048)
    program=orb_routine(assembler,0xf000,"""
    lda #$f2
    sta $f1
    lda #0
    ldx $ec
    cpx #6
    bcs shotgun
    ldy $98
    bne shotgun
    cpx #0
    beq selected
    lda #48
    bne selected
shotgun:
    lda #96
    cpx #15
    bcs blast
    cpx #6
    bcc selected
    lda #192
    bne selected
blast:
    lda #144
selected:
    sta $f0
    ldy #37
weapon:
    tya
    sec
    sbc $88
    bcs in_range
    lda #0
in_range:
    clc
    adc $f0
    tax
    lda $f300,x
    sta $47
    lda $f200,x
    sta $5c
    sta $42
    dey
    bpl weapon
    lda #0
    sta $5c
    sta $4a
    lda #$02
    sta $49
    lda #5
    sta $45
    lda #$3a
    sta $47
    lda $98
    asl a
    asl a
    asl a
    asl a
    sta $88
    sta $51
    lda #$f5
    sta $89
    lda $e0
    and #2
    asl a
    asl a
    asl a
    sta $9a
    lda #$f6
    sta $9b
    lda $e9
    asl a
    asl a
    asl a
    asl a
    ora #15
    tax
    lda #$f7
    sta $f1
    lda #16
    ldy $ea
    bne expression
    lda #32
    ldy $ec
    bne expression
    lda #48
    ldy $e9
    cpy #3
    bcc expression
    lda $8b
    cmp #32
    bcc idle_face
    lda #$e0
    bne expression
idle_face:
    lda $e8
    and #127
    cmp #5
    bcs glance
    lda #80
    bne expression
glance:
    lda $e8
    and #64
expression:
    sta $f0
    ldy #15
    sta $42
meter:
    lda $f760,y
    sta $48
    lda $f400,x
    sta $4e
    lda ($88),y
    sta $4f
    lda $f770,y
    sta $48
    lda ($f0),y
    sta $5c
    lda ($9a),y
    sta $4e
    lda $f780,y
    sta $48
    lda #0
    sta $4f
    lda $f1a0,y
    sta $47
    sta $42
    dex
    dey
    bpl meter
    lda #$37
    sta $45
    rts
""")
    assert len(program)<0x180
    bank[:len(program)]=program
    audio=orb_routine(assembler,0xf180,"""
    ldx $ec
    lda $f1c0,x
    sta $57
    lda $f1e0,x
    sta $59
    rts
""")
    bank[0x180:0x180+len(audio)]=audio
    bank[0x1c0:0x1d3]=bytes((4,6,8,6,4,4,5,7,22,26,31,27,24,21,18,16,13,10,8))
    bank[0x1e0:0x1f3]=bytes((1,3,4,6,8,2,5,8,2,1,2,3,4,6,8,10,11,13,15))
    pistol=bytes.fromhex("3c 7e 7e 7e 7e 3c 3c 3c 3c 3c 3c 24 24 24 3c 3c 24 24 3c 18")
    barrel=bytes.fromhex("7e ff ff 7e 7e ff ff 7e 7e 7e 3c 3c 3c 3c 3c 24 24 24 24 24 24 24 24 3c 24 3c 18")
    burst=bytes.fromhex("3c db ff 7e ff 5e 3c 52 18 08 10")
    for i,art in enumerate((pistol,pistol+burst,
                            barrel,barrel+burst,barrel[:4]+barrel[12:])):
        pos=48*i
        bank[0x200+pos:0x200+pos+len(art)]=art
        steel=[0x04,0x06,0x08,0x06]*6
        grip=[0x36]*5 + ([0x24,0x28]*3 if i>=2 else [])
        tones=bytearray((grip+steel*2)[:48])
        if i in (1,3):
            muzzle=len(art)-len(burst)
            tones[muzzle:muzzle+len(burst)]=bytes([0x1e,0x2e,0x0e,0x2a,0x1e,0x2e,0x28,0x1e,0x2a,0x2c,0x26])
        bank[0x300+pos:0x330+pos]=tones
    bank[0x1a0:0x1b0]=bytes((0x3a,0x3a,0x3a,0x3a,0x38,0x3a,0x38,0x3a,0x3c,0x3c,0x3a,0x38,0x26,0x24,0x24,0x24))
    for n,rows in enumerate(((7,5,5,5,7),(2,6,2,2,7),(7,1,7,4,7),(7,1,7,1,7),
                             (5,5,7,1,1),(7,4,7,1,7),(7,4,7,5,7))):
        for y in range(16):
            digit=rows[(12-y)//2] if 3<=y<=12 else 0
            for addr,bits in ((0x400,digit<<4),(0x500,digit<<4),(0x600,digit<<1)):
                if not 3<=y<=12: bits=0xff if y in (0,15) else 0
                if addr==0x500: bits=int(f'{bits:08b}'[::-1],2)
                bank[addr+16*n+y]=bits
    # Top to bottom. The TIA scans the table backward.
    for i,face in enumerate((
        (60,126,126,126,54,54,118,126,102,60),
        (60,126,126,90,66,126,102,102,66,60),
        (60,126,126,102,90,90,118,66,126,60),
        (60,126,126,126,90,90,118,126,102,60),
        (60,126,126,126,108,108,118,126,102,60),
        (60,126,126,126,66,126,118,126,102,60))):
        rows=[0,0]+list(face[:4])+[face[4]]*2+list(face[5:8])+[face[8]]*2+[face[9]]+[0,0]
        bank[0x700+i*16:0x710+i*16]=bytes(v>>1 for v in reversed(rows))
    bank[0x7e0:0x7f0]=bytes(v>>1 for v in (0,0,60,102,66,126,118,126,90,90,90,126,126,60,0,0))
    for i,ink in enumerate((0x48,0x2c,0xca)):
        bank[0x760+16*i:0x770+16*i]=bytes(0x08 if y in (0,15) else ink for y in range(16))
    # Match the quantized camera cell used to generate the wall packet.
    choose=orb_routine(assembler,0xf790,"""
    ldx #251
    lda $81
    cmp #72
    bcc ready
    ldx #0
    lda $80
    cmp #96
    bcc ready
    ldx #252
    cmp #168
    bcc ready
    inx
    lda $81
    cmp #120
    bcc ready
    inx
ready:
    rts
""")
    assert len(choose)<=0x50
    bank[0x790:0x790+len(choose)]=choose
    return bank


def route_map(assembler):
    bank=results_bank(assembler)
    for y in range(192):
        for page in range(7):
            bank[page*256+y]=15 if page==3 else 0
    # Original 40-pixel landscape. Keep the low nibble of right PF0
    # at 15 so the results kernel always selects the blank digit.
    font=dict(TEXT_FONT, X=(10,10,4,10,10))
    def line(y, bits, ink):
        row=191-y
        for base,half in ((0,bits[:20]),(0x300,bits[20:])):
            bank[base+row] |= sum(v<<(i+4) for i,v in enumerate(half[:4]))
            bank[base+256+row]=sum(v<<(7-i) for i,v in enumerate(half[4:12]))
            bank[base+512+row]=sum(v<<i for i,v in enumerate(half[12:]))
        bank[0x600+row]=ink
    for label,top,color in (("NEXT",12,0x2e),("PLANT",31,0x48),("PRESS FIRE",168,0x86)):
        for k in range(10):
            pixels=[(font[c][k//2]>>i)&1 for c in label for i in (3,2,1,0)]
            if label=="NEXT": pixels.insert(4,0)
            if label=="PLANT": pixels.insert(16,0)
            if label=="PRESS FIRE": pixels[20:24]=[0]
            line(top+k,([0]*((41-len(pixels))//2)+pixels+[0]*40)[:40],color)
    for y in range(50,156):
        bits=[0]*40
        ink=0x44
        if y<69:
            span=(68-y)//4
            bits[30-span:31+span]=[1]*(2*span+1)
            ink=0x86
        elif y<100:
            ink=0x0a
            for x,top,w in ((24,82,13),(26,72,2),(32,72,2),(29,78,3)):
                if y>=top:
                    bits[x:x+w]=[1]*w
            if 88<=y<95:
                bits[26:35]=[1,0,0]*3
                ink=0x2a
        elif y<128:
            if (y-100)%8<5:
                x=27-(y-100)*16//28
                bits[x:x+2]=[1,1]
            ink=0x2e
        else:
            ink=0x68
            width=min(7,3+(y-128)//3)
            bits[10-width:11+width]=[1]*(width*2+1)
            if y>=140:
                bits[7:14]=[0]*7
            if y>=152:
                bits=[1]*40
        line(y,bits,ink)
    return bank


def scene_bank(shared,bank_id):
    """Same raster code in each bank, with local TIA color and row tables."""
    scene=shared.copy()
    # Player 1 draws debris below the horizon before doubling as the gun.
    if bank_id==0:
        scene[0x48d]=0x76
    base,trim,ceiling={
        0:(0xf4,0xf8,0x04), 251:(0x08,0x0c,0x04),
        252:(0x82,0x9c,0x02),253:(0xc2,0xd6,0x04),254:(0x02,0x46,0x00)
    }[bank_id]
    for y in range(128):
        light=trim if y in (46,48,78,80,108,110) else base
        if y%16 in (0,1):
            light=base&0xf0
        if bank_id==0 and 52<=y<=76:
            light=0x02 if y%8 else 0x08
        if y<23 and bank_id!=253:
            light=0x06
        scene[0x80+y]=light
        for offset in (0x100,0x180):
            if y>=64:
                scene[offset+y]=ceiling if y%24>1 else 0x02
            elif bank_id==251:
                scene[offset+y]=0x0a if y%12<3 else 0x02
            elif bank_id==254:
                scene[offset+y]=0x42 if y<12 else 0x40
            elif bank_id==0 and y<19:
                scene[offset+y]=0x04
        if bank_id==253:
            if y>=64:
                slot=0 if y<80 else 1 if y<96 else 2
            else:
                slot=(3,8,7,6,5,4)[sum(y>=t for t in (12,24,36,48,56))]
                scene[0x80+y]=0x28 if y<48 else 0xd4
                scene[0x100+y]=scene[0x180+y]=0x86 if y%10<2 else 0x82
            scene[y]=scene[0x620+y]=slot
    return scene


def build():
    walls = list(room_walls())
    walls.extend((((13.75,3.73),(14.48,3.73),4),((13.75,4.34),(13.75,3.73),4)))
    walls.extend((a,b,True) for a,b in LEDGE)
    for left, top, right, bottom in PILLARS:
        corners = [(left,top),(right,top),(right,bottom),(left,bottom)]
        walls.extend((corner,corners[(i+1)%4],2) for i,corner in enumerate(corners))
    leaves = []
    for lo,hi in ((-1,5),(5,8.5),(8.5,17)):
        nodes = []
        assert partition(list(clipped_leaf_walls(walls,lo,hi)),nodes)==0
        leaves.append(nodes)
    poses = []
    starts, counts, index_lo = [], [], []
    for row in range(24):
        y = (row+.5)*.5-3.25
        columns = [column for column in range(32) if is_open((column+.5)*.5,y)]
        if columns:
            assert columns == list(range(columns[0],columns[-1]+1))
        starts.append(columns[0] if columns else 0)
        counts.append(len(columns))
        index_lo.append(len(poses)&255)
        poses.extend(((column+.5)*.5,y) for column in columns)
    assert len(poses)<=256

    tables = {
        'door_trim': (0xF6F0,bytes((224,208,160,80,160,208,224))),
        'ground': (0xF100, bytes((0xF2 if y<22 else 0x0e if y<25 else 0x04 if y<50 else 0x02) if y<64 else
                                 (0x02 if y<96 else 0x00) for y in range(128))),
        'texture': (0xF080, bytes(((0xF4 if y%16 in (0,1) else 0xF2 if y>=24 else 0x06) if y<64 else
                                  (0xF2 if y<80 else 0xF6 if y in (80,81) else 0xF4 if y<96 else 0xF8 if y in (96,97,112,113) else 0xF4 if y<112 else 0xF6))
                                  if y%12!=11 else 0x02 for y in range(128))),
        'hud_frame': (0xF700,b''),
        'hud_window': (0xF710,b''),
        'face': (0xF720,b''),
        'kill_bars': (0xF6B8,b''),
        'armor_ink': (0xF7C0,b''),
        'hud_steel': (0xF7E0,b''),
        'high_view': (0,bytes((0xf030+i*41)>>8 for i in range(48))),
        'cell_offset': (0,bytes((0,36,24,12))),
        'group_rows': (0xF746,bytes((2,1,1))),
        'pillar_left': (0xF5CA, bytes(round(p[0]*16) for p in PILLARS)),
        'pillar_right': (0xF5F0, bytes(round(p[2]*16) for p in PILLARS)),
        'pillar_top': (0xF5E8, bytes(round((p[1]+3.25)*16) for p in PILLARS)),
        'pillar_bottom': (0xF5EC, bytes(round((p[3]+3.25)*16) for p in PILLARS)),
        'first_column': (0xF5D0, bytes(starts)),
        # Alternate the wall-only raster with the lower rows that combine
        # the same wall silhouette and the floor pattern. Set wall pixels
        # always win over the blue/green background in both rasters.
        'wall_scan_rows': (0xF620,bytes((3 if y>=96 else 0 if y<80 else 8) if y>=64 else 4+wall_band(63-y) for y in range(128))),
        'rows': (0xF000, bytes((0 if y<80 else 1 if y<96 else 2) if y>=64 else 12+wall_band(63-y) for y in range(128))),
        # Cosine uses the same sine table, starting sixteen headings later.
        'vx': (0xF6B0,b''),
        'vy': (0xF6A0,bytes(round(2*sin(h*pi/32))&255 for h in range(80))),
        'target_art': (0xF200,bytes(ENEMY[y-59] if 59<=y<59+len(ENEMY) else 0 for y in range(128))),
        'row_count': (0xF470,bytes(counts)),
        'first_index_lo': (0xF72E,bytes(index_lo)),
        'pf1': (0xF608,bytes((240 if n&1 else 0)|(15 if n&2 else 0) for n in range(16))),
        'pf2': (0xF6F8,bytes((15 if n&4 else 0)|(240 if n&8 else 0) for n in range(16))),
    }
    switched = {'door_trim','pf1','pf2','vx','vy','wall_scan_rows','rows','texture','ground','target_art','row_count','group_rows','first_index_lo','hud_frame','hud_window','face','kill_bars','armor_ink','hud_steel'}
    def assemble(labels):
        for resolving in (False,True):
            address = 0xF800
            code = bytearray()
            for line in SOURCE.splitlines():
                line = line.strip()
                if not line:
                    continue
                if line.endswith(':'):
                    labels[line[:-1]]=address
                    continue
                parts = line.split()
                if len(parts)==2 and parts[1]!='a' and parts[1].split(',')[0].split('+')[0].isidentifier():
                    name,_,index=parts[1].partition(',')
                    symbol,_,offset=name.partition('+')
                    target=labels[symbol] if resolving else labels.get(symbol,address)
                    if offset:
                        target+=int(offset)
                    if resolving and parts[0] in {'bcc','bcs','beq','bmi','bne','bpl'}:
                        assert -128<=target-address-2<=127,line
                    line=f'{parts[0]} ${target:04x}'+(f',{index}' if index else '')
                instruction=assembler.assemble(line,address)
                code.extend(instruction)
                address+=len(instruction)
        return code

    assembler=Assembler(MPU(),AddressParser(radix=10))
    provisional={name:address for name,(address,_) in tables.items() if name in switched}
    provisional.update({name:0xFF00 for name in tables if name not in switched})
    size=len(assemble(provisional.copy()))
    fixed_tables=bytearray()
    labels={}
    for name,(address,data) in tables.items():
        if name not in switched:
            address=0xF800+size+len(fixed_tables)
            fixed_tables.extend(data)
        labels[name]=address
    code=assemble(labels)
    assert len(code)==size
    fixed=bytes(code)+bytes(fixed_tables)
    assert len(fixed)<=2042,len(fixed)
    assert len(fixed) <= 0x728,len(fixed)
    fixed=bytearray(fixed.ljust(2042,b'\0'))
    for address, art in (
        (0x728, bytes.fromhex('18 38 20 24 3c 3c 3c 7e ff db db ff ff 7e 3c 7e 5a 7e 24 66')),
        (0x778, bytes.fromhex('7e ff db ff 7e')),
    ):
        fixed[address+59:address+59+len(art)] = art
    fixed=bytes(fixed)+bytes.fromhex('00 f8 00 f8 00 f8')
    shared=bytearray(2048)
    floor_extension=orb_routine(assembler,0xF440,FLOOR_EXTENSION)
    assert len(floor_extension)<=48
    shared[0x440:0x440+len(floor_extension)]=floor_extension
    near_rows=orb_routine(assembler,0xF4A0,NEAR_FLOOR_ROWS)
    shared[0x4a0:0x4a0+len(near_rows)]=near_rows
    prepare=orb_routine(assembler,0xF4E0,PREPARE_VIEW)
    assert len(prepare)<=32
    shared[0x4e0:0x4e0+len(prepare)]=prepare
    # COLUBK uses the same sky colors with either floor palette. The
    # outdoor lower rows are XORed with $80 by the gameplay kernel.
    window_colors=bytes((0x84 if y<30 else 0x8e if y<37 else 0x8a)
                        if y<64 else (0x9c if 64<=y<104 else 0x04)
                        for y in range(128))
    shared[0x500:0x600]=window_colors*2
    bob=orb_routine(assembler,0xF708,WEAPON_BOB)
    assert len(bob)<=0x26
    shared[0x708:0x708+len(bob)]=bob
    hazard=hazard_code(assembler)
    shared[0x749:0x749+len(hazard)]=hazard
    shared[0x77a:0x780]=bytes(PATH_TOP)
    for name in switched:
        address,data=tables[name]
        offset=address-0xF000
        shared[offset:offset+len(data)]=data
    def sprite(rows,start):
        data=bytearray(128)
        pixels=bytes.fromhex(rows)
        data[start:start+len(pixels)]=pixels
        return data
    dry=tables['ground'][1]
    shared[0x180:0x200]=bytes((0x86 if y%4==0 else 0x84) if y<64 else dry[y] for y in range(128))
    # Switch plate with a diagonal lever and a square handle. The exit
    # draws one wide amber plate while the computer banks repeat it in blue.
    shared[0x3bb:0x3cf]=bytes.fromhex('18 38 18 5a 7e 3c 7e db ff 7e 7e 3c 7e 5a 7e 24 24 66 66 00')
    shared[0x280:0x300]=sprite('ff 81 81 89 99 b1 a1 b9 b9 81 81 81 ff 00 00 00 18 18 18',61)
    projector=orb_routine(assembler,0xF6A0,ORB_PROJECT)
    projectile=orb_routine(assembler,0xF780,ORB_TICK)
    assert len(projectile)<=0x80
    shared[0x780:0x780+len(projectile)]=projectile
    shared[0x300:0x380]=sprite('3c 3c 3c 7e 7e 66 7e ff ff e7 c3 00',44)
    rom=bytearray(256*2048)
    shared[0x400:0x440]=bytes(1+h*180//48 for h in range(64))
    for bank_id in (0,251,252,253,254):
        scene=scene_bank(shared,bank_id)
        rom[bank_id*2048:(bank_id+1)*2048]=scene
    packets=[]
    for heading in range(64):
        for pose in poses:
            packet=wall_rows(leaves,pose,heading)
            slime_view=pose[0]>=10.4
            if slime_view:
                far, middle, near = slime_masks(pose,heading)
            else:
                far, near = carpet_masks(pose,heading)
            packet+=bytes((far,near))
            window=any(window_distance(pose,heading,column) is not None
                       for column in (6,7,8,9))
            packet+=bytes((guard_position(pose,heading,walls),middle if slime_view else window))
            packet+=bytes((near_floor_mask(pose,heading),))
            assert len(packet)==41
            packets.append(packet)
    assert len(packets)==240*48
    # One bank fits 48 low pointers and 48 records of 41 bytes.
    # All banks share the same high pointer table in the fixed bank.
    for page in range(240):
        offset=(page+1)*2048
        addresses=[0xf030+i*41 for i in range(48)]
        rom[offset:offset+48]=bytes(a&255 for a in addresses)
        records=b''.join(packets[page*48:(page+1)*48])
        rom[offset+48:offset+48+len(records)]=records
    rom[241*2048:242*2048]=score_bank(assembler)
    interaction_audio=orb_routine(assembler,0xF3C0,INTERACTION_AUDIO)
    assert len(interaction_audio)<=32
    rom[241*2048+0x3c0:241*2048+0x3c0+len(interaction_audio)]=interaction_audio
    warning=orb_routine(assembler,0xF3E0,"""
    lda $eb
    beq no_warning
    lda $e8
    and #63
    cmp #55
    bcc no_warning
    cmp #59
    bcs no_warning
    lda #6
    sta $55
    lda #19
    sta $57
    lda #7
    sta $59
    sec
    rts
no_warning:
    clc
    rts
    """)
    assert len(warning)<=32
    rom[241*2048+0x3e0:241*2048+0x3e0+len(warning)]=warning
    rom[242*2048:243*2048]=title_bank(assembler)
    rom[243*2048:244*2048]=results_bank(assembler)
    tour=attract_inputs()
    rom[247*2048:248*2048]=tour[:2048]
    rom[244*2048:244*2048+1280]=tour[2048:]
    shot_code=orb_routine(assembler,0xF500,SHOT_AND_SECRET)
    rom[244*2048+0x500:244*2048+0x500+len(shot_code)]=shot_code
    rom[245*2048:246*2048]=results_bank(assembler, game_over=True)
    rom[246*2048:247*2048]=results_bank(assembler, secret=True)
    rom[248*2048:249*2048]=results_bank(assembler, game_over=True, secret=True)
    rom[249*2048:250*2048]=dashboard(assembler)
    rom[250*2048:251*2048]=route_map(assembler)
    assert len(rom)==524288
    rom[-2048:]=fixed
    return rom


if __name__=='__main__':
    Path(__file__).with_name('Hangar-2600.3f').write_bytes(build())
