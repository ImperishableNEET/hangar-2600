from math import sin, cos, pi


def array(name, values, t="int"):
    return (
        "static const " + t + " " + name + "[]={" + ",".join(map(str, values)) + "};\n"
    )


walls = list(old.room_walls())
for x, y, r, b in old.PILLARS:
    q = [(x, y), (r, y), (r, b), (x, b)]
    walls.extend((q[i], q[(i + 1) % 4], 2) for i in range(4))
nodes = []
old.partition(walls, nodes)


def point(v):
    return [round(v[0] * 256), round(v[1] * 256) + 832]


with open("world.h", "w") as f:
    f.write("static const Node tree[]={\n")
    for (a, b, m), l, r in nodes:
        row = point(a) + point(b) + [int(m), l, r]
        f.write("{" + ",".join(map(str, row)) + "},\n")
    f.write("};\n")
    f.write(
        array(
            "recip",
            [65535] + [min(65535, 1048576 // i) for i in range(1, 5130)],
            "unsigned short",
        )
    )
    f.write(
        array("sine", [round(256 * sin(i * pi / 128)) for i in range(320)], "short")
    )
    f.write(array("tour", old.attract_inputs(), "u8"))
    f.write(
        array(
            "cells",
            [
                sum(
                    int(old.is_open(i * 0.5 + 0.25, r * 0.5 - 3)) << i
                    for i in range(32)
                )
                for r in range(24)
            ],
            "u32",
        )
    )
    f.write(
        array(
            "boxes",
            [
                round(v * 16) + (52 if i % 2 else 0)
                for p in old.PILLARS
                for i, v in enumerate(p)
            ],
            "u8",
        )
    )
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
    from mus import arrange
    notes, drums = arrange(notes, drums)
    f.write(array("notes", notes, "unsigned short"))
    f.write(array("envelope", [0]*4+[5,3,1,0,4,4,3,3,3,3,2,2], "u8"))
    kit = {
        ".": [], "K": [(14,4),(22,3),(29,3),(31,2),(31,1)],
        "S": [(7,4),(9,3),(12,3),(14,2),(18,2),(22,1)],
        "s": [(9,2),(12,2),(16,1)], "h": [(6,1),(9,1)],
        "t": [(17,3),(20,3),(25,2),(30,1)],
    }
    f.write(array("rhythm", [list(kit).index(d)*8 for d in drums],"u8"))
    f.write(array("kit", [pitch*8+vol for hits in kit.values()
                          for pitch,vol in hits+[(0,0)]*(8-len(hits))],"u8"))
    f.write(array("paths", old.PATH_TOP, "u8"))
    font = dict(old.TEXT_FONT)
    font.update(
        N=[9, 13, 13, 11, 9],
        M=[9, 15, 9, 9, 9],
        G=[6, 8, 10, 10, 6],
        X=[10, 10, 4, 10, 10],
        D=[12, 10, 10, 10, 12],
        O=[4, 10, 10, 10, 4],
        V=[10, 10, 10, 10, 4],
        K=[10, 12, 8, 12, 10],
        C=[6, 8, 8, 8, 6],
        U=[10, 10, 10, 10, 4],
    )
    for i, rows in enumerate(
        [
            "75557",
            "26227",
            "71747",
            "71717",
            "55711",
            "74717",
            "74757",
            "71111",
            "75757",
            "75717",
        ]
    ):
        font[str(i)] = [int(x) * 2 for x in rows]
    f.write(array("digits", [v for i in range(10) for v in font[str(i)]], "u8"))


    # Mixed case credit. P0 draws Im at twice the playfield resolution.
    letters = {
        'p': (0,0,6,5,5,5,6,4,4), 'e': (0,0,2,5,7,4,3,0,0),
        'r': (0,0,3,2,2,2,2,0,0), 'i': (1,0,1,1,1,1,1,0,0),
        's': (0,0,3,4,2,1,6,0,0), 'h': (4,4,6,5,5,5,5,0,0),
        'a': (0,0,6,1,7,5,7,0,0), 'b': (4,4,6,5,5,5,6,0,0),
        'l': (1,1,1,1,1,1,1,0,0),
    }
    credit = []
    for y in range(9):
        row = "0".join(format(letters[c][y], "0%db" % max(letters[c]).bit_length())
                       for c in "perishable")
        assert len(row) == 34
        credit.append(int(row[:2],2))
        credit.extend(int(row[i:i+8],2) for i in range(2,34,8))
    # Pack static title and results art in TIA stream order. The player sprite draws
    # the first two letters of the credit separately.
    title = []
    bit_order = [16,32,64,128,128,64,32,16,8,4,2,1,1,2,4,8,16,32,64,128]
    for label in ("HANGAR", "2600 FX", "NEET", "PRESS FIRE", "",
                  "GAME", "FINISHED", "OVER", "TIME", "KILLS", "ARMOR",
                  "ENTERING", "NUCLEAR", "PLANT"):
        name = label.replace(" ", "_") or "CREDIT"
        f.write(f"#define ART_{name} {len(title)}\n")
        advance = [5 if c in "MN" else 2 if c == "I" else 3 if c == " " else 4
                   for c in label]
        for row in range(5 if label else 9):
            columns = [0] * 40
            x = 2 if label in ("TIME", "KILLS", "ARMOR") else (42 - sum(advance)) // 2
            for c, width in zip(label, advance):
                glyph = 8 if c == "I" else font[c][row]
                for b in range(4):
                    if glyph & (8 >> b):
                        columns[x+b] = 1
                x += width
            if not label:
                for x in range(34):
                    columns[x+5] = bool(credit[row*5+((x+6)>>3)] & (128 >> ((x+6)&7)))
            for start, end in ((0,4), (4,12), (12,20), (20,24), (24,32), (32,40)):
                title.append(sum(bit_order[i%20] for i in range(start,end) if columns[i]))
    f.write(array("screenArt", title, "u8"))
