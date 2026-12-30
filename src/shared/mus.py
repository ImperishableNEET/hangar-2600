"""Optional local MUS score conversion for all three cartridge builders."""
import struct
from pathlib import Path


def events(path):
    with Path(path).open("rb") as wad:
        magic, count, offset = struct.unpack("<4sII", wad.read(12))
        if magic not in (b"IWAD", b"PWAD"):
            raise ValueError("Expected a Doom WAD")
        wad.seek(offset)
        entries = struct.iter_unpack("<II8s", wad.read(count * 16))
        pos, size = next((p, n) for p, n, name in entries
                         if name.rstrip(b"\0") == b"D_E1M1")
        wad.seek(pos)
        score = wad.read(size)
    magic, size, start = struct.unpack_from("<4sHH", score)
    if magic != b"MUS\x1a":
        raise ValueError("D_E1M1 must use MUS format")
    it = iter(score[start:start + size])
    tick = 0
    for event in it:
        kind, channel = (event >> 4) & 7, event & 15
        if kind == 6:
            return
        value = next(it)
        if kind == 1:
            if value & 128:
                next(it)
            yield tick, channel, value & 127
        elif kind == 4:
            next(it)
        if event & 128:
            delay = 0
            while True:
                b = next(it)
                delay = 128 * delay + (b & 127)
                if b < 128:
                    break
            tick += delay



def arrange(notes, drums):
    """Keep the public music unless a WAD is explicitly selected."""
    import os
    path = os.environ.get("HANGAR_WAD")
    if not path:
        return notes, drums
    # 140 MUS ticks/sec, 110 BPM, eight four-frame steps per quarter.
    attacks = {}
    beat = ["."] * 256
    priority = ".hstKS"
    for tick, channel, pitch in events(path):
        step = round(tick * 11 / 105)
        if step >= 512:
            break
        if channel == 1:
            attacks[step] = max(pitch, attacks.get(step, 0))
        elif channel == 15:
            hit = ("K" if pitch in (35, 36) else "S" if pitch in (38, 40)
                   else "t" if pitch in (41, 43, 45, 47, 48, 50) else "h")
            i = step // 2
            beat[i] = max(beat[i], hit, key=priority.index)
    if not attacks or 0 not in attacks:
        raise ValueError("Expected the original D_E1M1 guitar track")
    result = [0] * 512
    for step, pitch in attacks.items():
        # Buzzy bass register for the riff, brighter divide-by-six for solos.
        lead = pitch >= 60
        control = 12 if lead else 6
        divider = (16 if lead else 12) * 2 ** (((64 if lead else 40) - pitch) / 12)
        # Keep the three adjacent chromatic notes distinct on the coarse bass scale.
        divider = {46: 9, 47: 8, 48: 7}.get(pitch, divider)
        freq = max(0, min(31, round(divider) - 1))
        tone = control << 8 | freq << 3
        result[step] = tone | (1 if pitch in (40, 45) else 2)
        if step + 1 < 512 and step + 1 not in attacks and pitch not in (40, 45):
            result[step + 1] = tone | 3
    return result, "".join(beat)
