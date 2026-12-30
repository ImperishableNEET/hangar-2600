from pathlib import Path
import math, sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared"))
import hangar as base
from py65.assembler import Assembler
from py65.devices.mpu6502 import MPU
from py65.utils.addressing import AddressParser

assembler = Assembler(MPU(), AddressParser(radix=10))
rom = bytearray(10240)
used = set()


def put(addr, data, bank=1):
    start = addr - 0xF000 + 4096 * bank
    region = set(range(start, start + len(data)))
    assert not (used & region), hex(addr)
    used.update(region)
    rom[start : start + len(data)] = data


def asm(addr, source, bank=1):
    data = base.orb_routine(assembler, addr, source)
    put(addr, data, bank)
    print(hex(addr), len(data), hex(addr + len(data)))


# DPC / F8 switch stub valid from either bank.
for bank in range(2):
    put(0xFFFC, bytes.fromhex("80 f0 80 f0"), bank)
    asm(0xF080, "bit $fff9", bank)
asm(0xF083, "jmp $f100")
asm(0xF090, "bit $fff8")
asm(
    0xF093,
    """
    jmp $f0dd
    nop
    nop
    and #63
    tay
    ldx #0
    lda #8
    sta $8f
ray:
    lda ($84),y
"""
    + "".join(f"    asl a\n    rol ${144+i:02x},x\n" for i in range(8))
    + """
    iny
    tya
    and #63
    tay
    dec $8f
    bne ray
    cpx #8
    beq done
    ldx #8
    stx $8f
    bne ray
done:
    jmp $ff5b
""",
    0,
)
asm(0xF0DD, """
    sty $e8
    lda $82
    sec
    sbc #7
    jmp $f098
""", 0)
asm(0xF0EF, "bit $fff9", 0)
asm(0xF0F2, "rts")
# Each navigable square holds one cylindrical depth panorama. The
# visible arc wraps at 64. Top four bits are wall bands, low four floor.
grid = [
    "################",
    "##...###########",
    "#..#..#..#######",
    "#..............#",
    "#..#..#........#",
    "##...#######...#",
    "############...#",
    "################",
]
cells = [(x, y) for y, row in enumerate(grid) for x, c in enumerate(row) if c == "."]
print(len(cells))
assert len(cells) <= 55


def hazard(x, y):
    return 9 <= x < 13 and abs(y - (3.6 + 0.6 * math.sin((x - 9) * 2.3))) > 0.62


wall_bands = (1.15, 2.55, 7.8)
edge_scale = math.cos(6 * math.pi / 32)
distance_edges = sorted(wall_bands + tuple(t / edge_scale for t in wall_bands))

# The ray kernel transposes the three-bit count into bitplanes A, B, C.
# Inner rays use the even thresholds. Outer rays also use the odd ones.
# Keep the odd threshold bit for five columns at each edge (3.5 to 7.5 steps).
# Decode eight columns at a time, preserving the side and floor bitplanes.
asm(0xFF5B, """
    lda $92
    and #$f8
    sta $92
    lda $9a
    and #$1f
    sta $9a
    ldx #8
decode:
    lda $91,x
    ora $92,x
    sta $ee
    ora $90,x
    sta $ef
    lda $91,x
    and $92,x
    ora $90,x
    sta $91,x
    lda $90,x
    and $ee
    sta $90,x
    lda $ef
    sta $92,x
    txa
    beq done
    ldx #0
    beq decode
done:
    jmp $ffd0
""", 0)


# One bearing per opening cell. A blocked sightline has no console.
def bearing(x, y):
    dx, dy = 6.75 - (x + .5), 3.5 - (y + .5)
    if dx <= .5:
        return 255
    for i in range(1, 32):
        if grid[int(y + .5 + dy*i/32)][int(x + .5 + dx*i/32)] == "#":
            return 255
    return round(math.atan2(dy, dx)*32/math.pi) & 63


put(0xF083, bytes(bearing(x,y) for x,y in cells[:16]), 0)
asm(0xFFD0, """
    ldx $e8
    cpx #16
    bcs hidden
    lda $f083,x
    bpl found
hidden:
    lda #255
found:
    sta $e8
    jmp $f0ef
""", 0)
def sample(x, y, a):
    dx = math.cos(a)
    dy = math.sin(a)

    def at(d):
        return x + 0.5 + d * dx, y + 0.5 + d * dy

    for k in range(1, 500):
        u, v = at(k / 32)
        if grid[int(v)][int(u)] == "#":
            break
    distance = k / 32
    bits = 0
    # Three nested silhouettes and a surface mask for shaded corners.
    side = int(u - dx / 32) == int(u)
    # A ray can be used near the center or near the edge of the view.
    # Encode all seven radial distance classes in the original three bits.
    bits = sum(distance < threshold for threshold in distance_edges) << 5
    if not side and distance < 7.8:
        bits |= 16
    for i, d in enumerate((3.45, 2.15, 1.32, 0.76)):
        u, v = at(d)
        special = hazard(u, v) if x >= 8 else 2.7 < u < 6.8 and 3.02 < v < 4.0
        if d >= distance or not special:
            bits |= 8 >> i
    return bits


for i, (x, y) in enumerate(cells):
    put(
        0xF200 + i * 64,
        bytes(sample(x, y, (a - 0.5) * math.pi / 32) for a in range(64)),
        0,
    )
# ROM tables for camera and sprite alignment.
put(
    0xFA00,
    bytes(
        cells.index((x, y)) if (x, y) in cells else 255
        for y in range(8)
        for x in range(16)
    ),
)
put(0xFA80, bytes((i * 64) & 255 for i in range(56)))
put(0xFAC0, bytes(0xF2 + i // 4 for i in range(56)))
for a, f in [(0xFB00, math.cos), (0xFB40, math.sin)]:
    put(a, bytes(round(2 * f(i * math.pi / 32)) & 255 for i in range(64)))
put(
    0xFB80,
    bytes(sum(3 << (2 * i) for i in range(4) if n & (1 << i)) for n in range(16)),
)
put(
    0xFB90,
    bytes(sum(192 >> (2 * i) for i in range(4) if n & (1 << i)) for n in range(16)),
)
put(0xFBC0, bytes(min(140, 6 + 9 * i) for i in range(16)))


# The DPC decrements its pointer and addresses display ROM in reverse.
def display(offset, data):
    assert offset + len(data) <= 2048
    rom[8192 + offset : 8192 + offset + len(data)] = bytes(data)


def select(n, offset):
    ptr = 2047 - offset
    return f"    lda #{ptr&255}\n    sta ${0xf050+n:04x}\n    lda #{ptr>>8}\n    sta ${0xf058+n:04x}\n"


# Mirror the upper silhouettes below the horizon. Alternate a face mask
# with the corresponding wall band for a second apparent intensity.
def band(y):
    d = abs(y - 80)
    if y >= 110:
        return 4 + (y >= 121) + (y >= 135) + (y >= 150)
    if y in (80, 81):
        return 15
    if d < 16 and y % 4 == 0:
        return 3
    return 0 if d >= 43 else 1 if d >= 17 else 2


for i, (wall, floor, sky) in enumerate(
    ((0xF6, 0x82, 0x02), (0x06, 0x02, 0), (0x06, 0xC4, 2))
):
    fg, bg = [], []
    for y in range(192):
        if y < 110:
            shade = wall + (2 if y < 58 else 0)
            if y in (15, 37, 61, 96, 108):
                shade = wall - 4
            if y in (16, 38, 62, 97):
                shade = wall + 2
            if i == 1 and y in (37, 38, 39, 40):
                shade = 0x2c if y >= 39 else 0x0c
            if i == 0 and y in (80, 81):
                shade = 0x2e
            fg.append(shade)
            bg.append(sky if y < 80 else 4)
        else:
            edge = y in (110, 121, 135, 150)
            fg.append((0x2e if edge else 0x28) if i == 2 else 6 + (2 if edge else 0))
            bg.append(
                floor + (2 if (i == 2 and y % 13 < 2) or (i == 0 and y == 110) else 0)
            )
    display(i * 384, fg)
    display(i * 384 + 192, bg)
# Fetcher 2 reads this face only within the console window.
display(1152, [v for v in bytes.fromhex("ff 81 a5 a5 a5 a5 81 ff 00 00 00 81 ff") for _ in range(2)])
enemy = bytes.fromhex("42 66 7e 5a 7e 3c db ff bd bd 7e 3c 3c 66 66 c3")
display(1152 + 68, [b for b in enemy for _ in range(2)])
for i in range(2):
    offset = 1344 + i * 192
    if i:
        display(offset + 107, bytes.fromhex("24 42 18 3c 7e db ff 7e 3c 18 18 18"))
    display(
        offset + 119,
        [
            b
            for b in bytes.fromhex("18 3c 24 24 24 3c 3c 3c 24 3c 7e 5a 7e 7e ff ff")
            for _ in range(3)
        ],
    )
display(
    1728,
    [
        (
            0x2E
            if i < 119
            else (
                0x0C
                if i < 124
                else 0x08 if i < 136 else 0x04 if i < 146 else 0x28 if i < 152 else 0x38
            )
        )
        for i in range(192)
    ],
)
display(
    1920, [v for v in bytes.fromhex("ff 81 bd a5 a5 bd 81 99 81 ff") for _ in range(2)]
)
put(0xFC00, bytes(band(y) for y in range(168)))

# Attract playback supplies the same active-low controls as joystick 1.
demo = bytearray([255] * 512)
for at, length, mask in [
    (26, 13, 128),
    (54, 13, 64),
    (82, 2, 16),
    (106, 16, 64),
    (135, 4, 16),
    (159, 4, 32),
    (181, 16, 128),
    (206, 8, 16),
    (239, 1, 1),
    (259, 8, 16),
    (295, 1, 1),
    (312, 6, 16),
    (345, 16, 128),
    (380, 4, 16),
    (407, 1, 1),
    (430, 2, 16),
    (462, 1, 1),
]:
    demo[at : at + length] = bytes([255 ^ mask]) * length
put(0xFD00, demo, 0)
asm(0xF0D1, "bit $fff8")
asm(
    0xF0D4,
    """
    ldy $86
    lda ($8a),y
    sta $88
    jmp $f0e8
""",
    0,
)
asm(0xF0E8, "bit $fff9", 0)
asm(0xF0EB, "rts")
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
    "K.hK S.h. KKh. S.hK",
    "K.hK S.K. K.hK SSh.",
    "K..h h.K. S..h K.h.",
    "K.K. S.hK K.S. Sttt",
    "KK.h S.KK .Kh. S.K.",
    "K..K S.KK .K.K SStt",
    "K..h h.K. S..h K.K.",
    "K.KK S.K. K.S. Sstt",
]


def grid(rows, width):
    rows = [r.replace(" ", "") for r in rows]
    assert all(len(r) == width for r in rows)
    return "".join(rows)


drums = grid([grooves[i] for i in (0, 1, 0, 3, 2, 2, 0, 7, 4, 4, 4, 5, 6, 6, 1, 7)], 16)
tones = dict(
    e=(6, 11),
    g=(6, 9),
    a=(6, 8),
    b=(6, 7),
    c=(6, 6),
    d=(6, 5),
    E=(12, 31),
    G=(12, 26),
    A=(12, 23),
    X=(12, 21),
    B=(12, 20),
    C=(12, 19),
    D=(12, 17),
)
notes = []
for n in grid(riffs, 32):
    if n not in ".-":
        control, pitch = tones[n]
    env = 0 if n == "." else 3 if n == "-" else 2 if n.isupper() else 1
    notes.append((control << 8) | (pitch << 3) | env)
from mus import arrange
notes, drums = arrange(notes, drums)
kit = {
    ".": [],
    "K": [(14, 4), (22, 3), (29, 3), (31, 2), (31, 1)],
    "S": [(7, 4), (9, 3), (12, 3), (14, 2), (18, 2), (22, 1)],
    "s": [(9, 2), (12, 2), (16, 1)],
    "h": [(6, 1), (9, 1)],
    "t": [(17, 3), (20, 3), (25, 2), (30, 1)],
}

# Pack control in bit 7, articulation in bits 5-6 and pitch in bits 0-4.
put(0xF800, bytes(((n >> 8) == 12) * 128 | (n & 3) << 5 | (n >> 3) & 31 for n in notes))
put(0xF100, bytes(list(kit).index(d) * 8 for d in drums), 0)
put(
    0xFF90,
    bytes(
        pitch * 8 + vol
        for hits in kit.values()
        for pitch, vol in hits + [(0, 0)] * (8 - len(hits))
    ),
    0,
)
put(0xFFC0, bytes([0] * 4 + [5, 3, 1, 0, 4, 4, 3, 3, 3, 3, 2, 2]), 0)
asm(0xF0F3, "bit $fff8")
asm(0xF0F6, "jmp $ff00", 0)
asm(0xF0F9, "bit $fff9", 0)
asm(0xF0FC, "jmp $f740")
asm(
    0xFF00,
    """
    lda $e4
    ldx #6
    cmp #128
    bcc bass
    ldx #12
bass:
    stx $16
    and #31
    sta $18
    lda $e4
    and #96
    lsr a
    lsr a
    lsr a
    sta $e5
    lda $89
    and #3
    ora $e5
    tax
    lda $ffc0,x
    sta $1a
    lda #8
    sta $15
    lda $e0
    beq drums
    dec $e0
    clc
    adc #6
    sta $17
    lda #9
    sta $19
    jmp $f0f9
drums:
    lda $87
    lsr a
    lda $86
    ror a
    tax
    lda $89
    and #7
    ora $f100,x
    tax
    lda $ff90,x
    pha
    and #7
    sta $19
    pla
    lsr a
    lsr a
    lsr a
    sta $17
    jmp $f0f9
""",
    0,
)
# Frame state: 80/81 position, 82 yaw, 83 mode, 84/85 panorama pointer,
# 86/87 fourth-frame clock, 88 joystick, 89 subframe, 8a/b demo address,
# 8c health, 8d kills, 8e fire latch. e0..ef hold actor and sound state.
asm(
    0xF100,
    """
    sei
    cld
    ldx #255
    txs
    lda #0
clear:
    sta $00,x
    dex
    bne clear
    lda #1
    sta $0a
    lda #7
    sta $05
    lda #5
    sta $04
    lda #2
    sta $01
    jsr $f400
sync:
    lda #2
    sta $00
    sta $02
    sta $02
    sta $02
    lda #0
    sta $00
    lda #42
    sta $0296
    lda $83
    beq screen
    cmp #3
    bcs screen
    jsr $f500
    jsr $f5c0
blank:
    lda $0284
    bne blank
    ldy #88
    sta $02
    sta $01
    jmp $f200
screen:
    jsr $f700
screenblank:
    lda $0284
    bne screenblank
    sta $02
    ldy #0
    ldx #4
    sta $01
    jmp $f240
overscan:
    lda #2
    sta $01
    lda #34
    sta $0296
    lda #0
    sta $1b
    sta $1c
    sta $0e
    sta $0f
    sta $09
    jsr $f300
    jsr $f400
wait:
    lda $0284
    bne wait
    sta $02
    sta $02
    sta $02
    jmp sync
""",
)


# Count code through the overscan entry to generate both kernel exits.
def find_code(pattern):
    return 0xF000 + rom.index(bytes.fromhex(pattern), 4096) - 4096


overscan = find_code("a9 02 85 01 a9 22")
asm(
    0xF200,
    f"""
line:
    ldx $fba8,y
    lda $a0,x
    sta $0e
    lda $b0,x
    sta $0f
    lda $f012
    sta $1b
    lda $f00b
    sta $1c
    lda $f009
    sta $09
    lda $c0,x
    sta $0f
    lda $d0,x
    sta $0e
    lda $f008
    sta $08
    lda $f00c
    sta $07
    sta $02
    iny
    bne line
    jmp $f428
""",
)
# Independent 24-line HUD. A narrower P1 draws the face, PF1 carries
# health and kill counts. Scratch rows live outside the eight world bands.
faces = [
    [60, 126, 126, 126, 90, 90, 118, 126, 102, 60],
    [60, 126, 126, 126, 54, 54, 118, 126, 102, 60],
    [60, 126, 126, 126, 108, 108, 118, 126, 102, 60],
    [60, 126, 126, 126, 66, 126, 118, 126, 102, 60],
    [60, 126, 126, 102, 90, 90, 118, 66, 126, 60],
    [60, 126, 126, 90, 66, 126, 102, 102, 66, 60],
    [60, 126, 126, 126, 90, 90, 118, 66, 90, 60],
]
put(0xF18A, bytes(v >> 1 for face in faces for v in face))
put(0xF1D0, bytes([0, 10, 0, 20, 0, 10, 20, 0]))
put(0xF1D8, bytes([0, 5, 10, 15, 20, 25]))
put(
    0xF1E0,
    bytes(
        int(row) * 4
        for digit in ["75557", "26227", "71747", "71717", "55711", "74717"]
        for row in digit
    ),
)
put(0xF2E8, bytes([10, 10] + [i // 2 for i in range(20)]))
put(
    0xFBD0,
    bytes(
        int(f"{int(v):03b}"[::-1], 2) * 4
        for n in ["75557", "26227", "71747", "71717", "55711", "74717"]
        for v in n
    ),
)
put(0xFCC0, bytes([5, 5] + [min(i // 4, 4) for i in range(20)] + [5, 5]))
put(
    0xFCD8,
    bytes(
        [0, 0]
        + [
            ink
            for ink in [0x24, 0x26, 0x3A, 0x38, 0x3E, 0x3C, 0x38, 0x3A, 0x3A, 0x3A]
            for _ in range(2)
        ]
        + [0, 0]
    ),
)
asm(
    0xF428,
    f"""
    lda #5
    sta $05
    lda #0
    sta $1b
    sta $0f
    sta $1c
    sta $0e
    lda #8
    sta $09
    lda #$4a
    sta $08
    sta $02
loop:
    lda #2
    sta $09
    ldx $fcc0,y
    lda $a9,x
    sta $0e
    ldx $f2e8,y
    lda $90,x
    sta $1c
    lda $fcd8,y
    clc
    adc $ed
    sta $07
    ldx $fcc0,y
    lda $d9,x
    sta $0e
    sta $02
    iny
    cpy #22
    bne loop
    lda #8
    sta $09
    sta $02
    jmp ${overscan:04x}
""",
)
asm(
    0xF2AA,
    """
    ldy $8c
    ldx $f1d8,y
    ldy #0
hp:
    lda $f1e0,x
    sta $00a9,y
    inx
    iny
    cpy #5
    bne hp
    ldy $8d
    ldx $f1d8,y
    ldy #0
kills:
    lda $fbd0,x
    sta $00d9,y
    inx
    iny
    cpy #5
    bne kills
    lda #0
    sta $ae
    sta $de
    sta $9a
    sta $ed
    lda $8c
    cmp #3
    bcs healthy
    lda #$10
    sta $ed
healthy:
    jmp $f54e
""",
)
asm(
    0xF54E,
    """
    lda $89
    and #127
    cmp #5
    bcs glance
    lda #30
    bne mood
glance:
    lda $89
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    tax
    lda $f1d0,x
mood:
    ldx $e0
    beq idle
    lda #40
idle:
    jmp $f3a8
""",
)
asm(
    0xF3A8,
    """
    ldx $e6
    beq neutral
    dec $e6
    lda #50
neutral:
    ldx $e7
    beq draw
    dec $e7
    lda #60
draw:
    tax
    ldy #0
copy:
    lda $f18a,x
    sta $0090,y
    inx
    iny
    cpy #10
    bne copy
    rts
""",
)
asm(
    0xF240,
    f"""
    jmp first
line:
    sta $02
first:
    lda $0090,y
    sta $0d
    lda ($f0),y
    sta $0e
    lda ($f2),y
    sta $0f
    lda ($f8),y
    sta $08
    lda $00c0,y
    sta $0d
    lda ($f4),y
    sta $0e
    lda ($f6),y
    sta $0f
    dex
    bne line
    ldx #4
    iny
    cpy $88
    bne line
    jmp $f4da
""",
)
asm(
    0xF300,
    """
    inc $89
    lda $89
    and #3
    bne ready
    inc $86
    bne ready
    inc $87
ready:
    lda $0282
    and #1
    beq reset
    lda $83
    beq title
    cmp #3
    bcs endgame
    lda $0280
    sta $88
    bit $0c
    bmi released
    dec $88
released:
    lda $83
    cmp #2
    bne controls
    lda $88
    cmp #255
    bne reset
    lda $87
    cmp #2
    bcs reset
    clc
    adc #$fd
    sta $8b
    jsr $f0d1
controls:
    jsr $f480
    jmp $f580
endgame:
    bit $0c
    bmi up
    lda $8e
    bne end
reset:
    lda #0
    sta $83
    sta $86
    sta $87
    sta $19
    sta $1a
    inc $8e
    rts
up:
    lda #0
    sta $8e
end:
    rts
title:
    bit $0c
    bmi idle
    lda $8e
    bne end
    ldx #1
    bne begin
idle:
    lda #0
    sta $8e
    lda $86
    cmp #55
    bcc end
    ldx #2
begin:
    stx $83
    lda #0
    sta $86
    sta $87
    sta $89
    sta $82
    sta $8d
    sta $e0
    sta $e1
    sta $e2
    sta $e3
    sta $e6
    sta $e7
    sta $8a
    sta $8e
    lda #24
    sta $80
    lda #56
    sta $81
    lda #5
    sta $8c
    rts
""",
)
asm(
    0xF400,
    """
    lda $83
    beq leave
    cmp #3
    bcs leave
    lda $81
    and #$f0
    sta $85
    lda $80
    lsr a
    lsr a
    lsr a
    lsr a
    ora $85
    tax
    ldy $fa00,x
    lda $fa80,y
    sta $84
    lda $fac0,y
    sta $85
    jsr $f090
leave:
    rts
""",
)
asm(
    0xF480,
    """
    lda $89
    and #3
    bne step
    bit $88
    bpl right
    lda $88
    and #64
    bne step
    dec $82
    jmp clamp
right:
    inc $82
clamp:
    lda $82
    and #63
    sta $82
step:
    lda $88
    and #$30
    cmp #$30
    beq blocked
    ldx $82
    and #$10
    beq forward
    txa
    eor #32
    tax
forward:
    clc
    lda $80
    adc $fb00,x
    sta $ee
    clc
    lda $81
    adc $fb40,x
    sta $ef
    and #$f0
    sta $84
    lda $ee
    lsr a
    lsr a
    lsr a
    lsr a
    ora $84
    tax
    lda $fa00,x
    bmi blocked
    lda $ee
    sta $80
    lda $ef
    sta $81
blocked:
    rts
""",
)
asm(
    0xF500,
    """
    lda #0
    sta $0d
    lda #7
    sta $05
    lda #1
    sta $0a
    ldx #7
expand:
    lda $90,x
    and #15
    tay
    lda $fb90,y
    sta $b0,x
    lda $90,x
    lsr a
    lsr a
    lsr a
    lsr a
    tay
    lda $fb80,y
    sta $a0,x
    lda $98,x
    and #15
    tay
    lda $fb90,y
    sta $d0,x
    lda $98,x
    lsr a
    lsr a
    lsr a
    lsr a
    tay
    lda $fb80,y
    sta $c0,x
    dex
    bpl expand
    jsr $f7f2
    lda #255
    sta $a8
    sta $b8
    sta $c8
    sta $d8
    jmp $f2aa
""",
)
asm(
    0xF580,
    """
    ldx $86
    lda $87
    and #1
    beq first
    lda $f900,x
    jmp play
first:
    lda $f800,x
play:
    sta $e4
    jmp $f0f3
""",
)
asm(
    0xF3C8,
    """
    ldx #47
    lda #0
blank:
    sta $90,x
    dex
    bpl blank
    lda $83
    beq name
    jmp other
name:
    ldx #8
copy:
    lda $f093,x
    sta $a2,x
    dex
    bpl copy
other:
    jsr $f598
    jsr $f4ea
    jsr $f0bc
    lda $89
    and #32
    beq bright
    lda #42
    bne set
bright:
    lda #48
set:
    sta $88
    rts
""",
)
asm(
    0xF4EA,
    """
    lda $83
    cmp #3
    bne done
    ldx #8
tail:
    lda $fef0,x
    sta $e0,x
    dex
    bpl tail
done:
    rts
""",
)
asm(
    0xF0BC,
    """
    lda $83
    beq skip
    ldx $8c
    ldy #18
    jsr $f0d4
    ldx $8d
    ldy #12
    jmp $f0d4
skip:
    rts
""",
)
# Falls through to the bank return RTS at $f0eb.
asm(
    0xF0D4,
    """
    lda $f1d8,x
    tax
    lda #5
    sta $88
digit:
    lda $fbd0,x
    asl a
    asl a
    asl a
    sta $00c0,y
    inx
    iny
    dec $88
    bne digit

""",
)
asm(
    0xF598,
    """
    ldx #31
mid:
    lda $f09c,x
    ldy $83
    beq put
    lda $f7cb,x
    cpy #4
    bne put
    lda $fba0,x
put:
    sta $c0,x
    dex
    bpl mid
    jmp $f56e
""",
)
asm(
    0xF56E,
    """
    ldx #15
tail:
    lda $fbf0,x
    sta $b0,x
    lda $fcf0,x
    sta $e0,x
    dex
    bpl tail
    rts
""",
)
asm(
    0xF4DA,
    f"""
    cpy #48
    beq done
    ldx #24
pad:
    sta $02
    dex
    bne pad
done:
    sta $02
    jmp ${overscan:04x}
""",
)
asm(
    0xF5C0,
    """
    lda $81
    cmp #80
    bcs dark
    lda $80
    cmp #144
    bcs slime
    cmp #96
    bcs blue
"""
    + select(0, 0)
    + select(1, 192)
    + """
    jmp actor
blue:
"""
    + select(0, 384)
    + select(1, 576)
    + """
    jmp actor
slime:
"""
    + select(0, 768)
    + select(1, 960)
    + """
    jmp actor
dark:
    lda $89
    and #40
    bne shadow
    jmp blue
shadow:
"""
    + select(0, 576)
    + select(1, 1252)
    + """
actor:
    lda #127
    sta $f042
    lda #107
    sta $f04a
    lda $e1
    cmp #3
    beq armor
    cmp #2
    beq plate
    cmp #1
    beq enemy
"""
    + select(2, 1252)
    + """
    jsr $fca8
    jmp gun
armor:
    lda #99
    sta $f042
    lda #79
    sta $f04a
plate:
"""
    + select(2, 1852)
    + """
    jmp gun
enemy:
    lda #59
    sta $f042
    lda #27
    sta $f04a
"""
    + select(2, 1152)
    + """
gun:
    lda $e0
    beq idle
"""
    + select(3, 1536)
    + """
    jmp color
idle:
"""
    + select(3, 1344)
    + """
color:
"""
    + select(4, 1728)
    + """
    ldx $e1
    beq monitor_ink
    cpx #3
    bne normal
    lda #$ca
    bne ink
normal:
    cpx #2
    beq gold
    lda #$46
    bne ink
gold:
    lda #$2e
    bne ink
monitor_ink:
    lda #$9c
ink:
    sta $06
    lda $e2
    ldx #0
    jsr $f6e0
    lda #68
    ldx #1
    jsr $f6e0
    sta $02
    sta $2a
    sta $02
    sta $2b
    rts
""",
)
asm(0xFCA8, """
    lda $e8
    bmi done
    sec
    sbc $82
    clc
    adc #8
    and #63
    cmp #16
    bcs done
    tax
    jmp $f471
done:
    rts
""")
asm(0xF471, """
    lda $fbc0,x
    sta $e2
    lda #101
    sta $f04a
    jmp $f234
""")
# Both fetcher starts are in DPC page 3. Only the low byte changes.
asm(0xF234, """
    lda #189
    sta $f052
    jmp $f6f2
""")
asm(0xF7F2, """
    lda #0
    sta $af
    sta $bf
    sta $cf
    sta $df
    rts
""")
asm(0xF6F2, """
    lda $89
    and #16
    beq $f6f1
    lda $fdf0,x
    sta $ee
    jmp $f5b3
""")
# The in-range CMP in the bearing routine leaves carry clear.
# Subtract 15 to turn the horizontal position into a PF register.
asm(0xF5B3, """
    lda $e2
    sbc #14
    and #$60
    lsr a
    tax
    lda $ee
    sta $af,x
    rts
""")
# A single PF bit marks the status light. The P0 face travels with it.
def lamp(i):
    # The four PF registers run in alternating directions. PF0 is
    # unavailable, so clamp the light to the closest drawable bit.
    x = 6 + 9*i
    if x < 15:
        return 0
    group = (x - 15) // 32
    start = (16, 48, 96, 128)[group]
    col = max(0, min(7, (x + 4 - start) // 4))
    return 1 << (col if group & 1 else 7-col)


put(0xFDF0, bytes(lamp(i) for i in range(16)))
asm(
    0xF6E0,
    """
    sec
    sta $02
divide:
    sbc #15
    bcs divide
    eor #7
    asl a
    asl a
    asl a
    asl a
    sta $20,x
    sta $10,x
    rts
""",
)
asm(
    0xF700,
    """
    lda #0
    sta $09
    sta $19
    sta $1a
    sta $0a
    ldx #$fd
    lda $83
    beq page
    ldx #$fe
    cmp #3
    beq page
    inx
page:
    stx $f1
    stx $f3
    stx $f5
    stx $f7
    stx $f9
    lda #0
    sta $f0
    lda #48
    sta $f2
    lda #96
    sta $f4
    lda #144
    sta $f6
    lda #192
    sta $f8
    jmp $f3c8
""",
)
asm(
    0xF740,
    """
    lda #0
    sta $e1
    lda #72
    sta $e2
    jsr $f278
    lda $e1
    beq fight
    rts
fight:
    ldx $8d
    cpx #2
    bcs south
    lda $80
    cmp $f7f0,x
    bcc trigger
    lda #0
    beq facing
south:
    lda $80
    cmp #193
    bcc trigger
    lda #16
facing:
    sec
    sbc $82
    clc
    adc #8
    and #63
    cmp #16
    bcs trigger
    tax
    lda $fbc0,x
    sta $e2
    inc $e1
    lda $8d
    cmp #3
    bcc attack
    inc $e1
    bne trigger
attack:
    lda $89
    and #127
    bne trigger
    lda #20
    sta $e6
    dec $8c
    bne trigger
    lda #4
    sta $83
    rts
trigger:
    lda $88
    and #1
    beq fire
    lda #0
    sta $8e
    rts
fire:
    lda $8e
    bne end
    inc $8e
    lda #8
    sta $e0
    lda $e1
    beq end
    cpx #6
    bcc end
    cpx #11
    bcs end
    cmp #2
    beq exit
    inc $8d
    lda #0
    sta $e1
    rts
exit:
    lda #3
    sta $83
end:
    rts
""",
)
asm(
    0xF278,
    """
    lda $e3
    bne end
    lda $80
    cmp #32
    bcc end
    cmp #80
    bcs end
    lda $81
    cmp #40
    bcs check
    lda #5
    sta $8c
    sta $e3
    lda #40
    sta $e7
    rts
check:
    lda $82
    cmp #44
    bcc end
    cmp #53
    bcs end
    lda #3
    sta $e1
end:
    rts
""",
)
display(
    1948, [v for v in bytes.fromhex("66 66 ff ff ff 7e 7e 7e 7e 3c") for _ in range(2)]
)
put(0xF7F0, bytes([89, 147]))
font = dict(
    base.TEXT_FONT,
    U=(10,10,10,10,4),
    D=(12, 10, 10, 10, 12),
    C=(6, 8, 8, 8, 6),
    G=(6, 8, 10, 10, 6),
    V=(10, 10, 10, 10, 4),
    O=(4, 10, 10, 10, 4),
)


font.update(
    K=(10, 12, 8, 12, 10),
    **{"5": (14, 8, 14, 2, 14), "3": (14, 2, 6, 2, 14), "1": (4, 12, 4, 4, 14)},
)


def card(addr, lines):
    data = bytearray(240)
    lead = bytearray(48)
    mid = bytearray(48)
    for top, label, ink in lines:
        for i in range(5):
            pixels = "0".join(
                (
                    format(font[c][i], "04b")[
                        : 4 if c in "MN" else 1 if c == "I" else 3
                    ]
                    if c != "I"
                    else "1"
                )
                for c in label
            )
            assert len(pixels) <= 40, label
            if label in ("KILLS", "HP"):
                maximum = "3" if label == "KILLS" else "5"
                suffix = "0".join(
                    format(font[c][i], "04b")[:3] for c in "OF " + maximum
                )
                pixels = ("0000" + pixels).ljust(25, "0") + suffix
            else:
                pixels = pixels.center(40, "0")
            for j in range(4):
                x = (4, 12, 24, 32)[j]
                bits = pixels[x : x + 8]
                data[j * 48 + top + i] = int(bits[::-1] if j in (1, 3) else bits, 2)
            data[192 + top + i] = ink
            lead[top + i] = int(pixels[:4][::-1], 2) * 16
            mid[top + i] = int(pixels[20:24][::-1], 2) * 16
    for y in ((1, 16, 37) if addr == 0xFD00 else ()):
        for j, v in enumerate((0x3F, 255, 255, 0x3F)):
            data[j * 48 + y] = v
        data[192 + y] = 0x44
        mid[y] = 240
    if addr == 0xFD00:
        credit = dict(
            I=[1] * 7 + [0, 0],
            m=[0, 0, 26, 21, 21, 21, 21, 0, 0],
            p=[0, 0, 6, 5, 5, 5, 6, 4, 4],
            e=[0, 0, 2, 5, 7, 4, 3, 0, 0],
            r=[0, 0, 3, 2, 2, 2, 2, 0, 0],
            i=[1, 0, 0, 1, 1, 1, 1, 0, 0],
            s=[0, 0, 3, 4, 2, 1, 6, 0, 0],
            h=[4, 4, 6, 5, 5, 5, 5, 0, 0],
            a=[0, 0, 6, 1, 7, 5, 7, 0, 0],
            b=[4, 4, 6, 5, 5, 5, 6, 0, 0],
            l=[1] * 7 + [0, 0],
        )
        left, right = [], []
        for y in range(9):
            row = "0".join(
                format(credit[c][y], f"0{max(credit[c]).bit_length()}b")
                for c in "Imperishable"
            )
            # The r shoulder ends above the i stem. Tuck the s under its dot.
            row = row[:18] + row[19:]
            row = row[:19] + row[20:]
            assert len(row) == 40
            left.append(int(row[:4][::-1], 2) * 16)
            right.append(int(row[20:24][::-1], 2) * 16)
            for j, x in enumerate((4, 12, 24, 32)):
                seg = row[x : x + 8]
                data[j * 48 + 18 + y] = int(seg[::-1] if j & 1 else seg, 2)
            data[192 + 18 + y] = 0x9C
        put(0xF093, bytes(left))
        mid[18:26] = bytes(right[:8])
    if addr == 0xFD00:
        put(0xFBF0, lead[32:])
    if addr == 0xFD00:
        put(0xFCF0, mid[32:])
    put({0xFD00: 0xF09C, 0xFE00: 0xF7CB, 0xFF00: 0xFBA0}[addr], mid[:32])
    if addr == 0xFE00:
        # Mid-screen PF0 for the teaser replaces the title trim on rows 32-40.
        put(0xFEF0, mid[32:41])
    if addr != 0xFD00:
        assert not any(lead[:42])
    put(addr, data)


prompt = [(42, "PRESS FIRE", 0x2C)]
card(0xFD00, [(3, "HANGAR", 0x38), (10, "2600 DPC", 0x2C), (27, "NEET", 0x9C)] + prompt)
stats = [(12, "KILLS", 0x08), (18, "HP", 0x08)]
again = [(42, "PRESS FIRE", 0x86)]
card(0xFE00, [(0, "HANGAR", 0x28), (6, "FINISHED", 0x48)] + stats +
     [(24, "ENTERING", 0x08), (30, "NUCLEAR", 0x28), (36, "PLANT", 0x28)] + again)
card(0xFF00, [(0, "GAME", 0x48), (6, "OVER", 0x48)] + stats + again)
assert len(rom) == 10240
assert rom[0x10EB] == 0x60
assert all(rom[b + 0xFF8 : b + 0xFFC] == bytes(4) for b in (0, 4096))
(Path(__file__).resolve().parents[2] / "release/Hangar-DPC.dpc").write_bytes(rom)
