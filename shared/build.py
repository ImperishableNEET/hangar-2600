"""Standalone subset of Hangar 2600 build.py at 1f50e1c. Keep only the helpers used by this cartridge."""

OUTLINE = [
    (1.0,.45),(1.5,.05),(2.7,-.4),(5.3,-.4),(6.35,-.12),(7.7,.65),
    (8.5,1.1),(9.05,1.6),(9.9,1.9),(10.6,1.9),(11.4,2.4),(14.3,2.4),
    (15.55,2.8),(15.55,5.90),(15.25,6.25),(13.7,6.25),(13.55,4.32),
    (11.4,4.22),(10.5,4.1),(9.5,4.0),(8.2,3.9),(6.,3.62),
    (4.65,3.5),(2.,3.5),(1.,3.05),
]


PILLARS = [
    (4.98,0.56,5.32,0.92), (4.98,3.14,5.32,3.49),
    (7.48,0.99,7.86,1.37), (7.48,2.96,7.86,3.34),
]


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


PATH_TOP = (101,104,97,90,95,102)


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


TEXT_FONT = {
    'A': (4,10,14,10,10), 'B': (12,10,12,10,12),
    'E': (14,8,12,8,14), 'F': (14,8,12,8,8), 'H': (10,10,14,10,10),
    'I': (14,4,4,4,14), 'L': (8,8,8,8,14), 'M': (9,15,15,9,9),
    'N': (9,13,11,9,9), 'P': (12,10,12,8,8), 'R': (12,10,12,10,10),
    'S': (6,8,4,2,12), 'T': (14,4,4,4,4), '_': (0,0,0,0,14),
    ' ': (0,0,0,0,0), '0': (4,10,10,10,4),
    '2': (12,2,4,8,14), '6': (6,8,12,10,4),
}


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
