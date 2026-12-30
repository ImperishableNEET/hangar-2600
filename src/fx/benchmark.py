"""Count executed Thumb instructions in both FX cartridge calls per frame.

Run after make.py with python benchmark.py [ROM]. Requires Unicorn 2.
This models the driver's input and RAM interface, not ARM7 bus timing.
"""
from collections import Counter
from pathlib import Path
import argparse
import statistics
import struct

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_BLOCK
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_SP, UC_ARM_REG_PC

DATA = 0x40000800
GAME = 0x40001800
RETURN = 0x1000


def measure(rom):
    if len(rom) != 32768:
        raise ValueError("Expected a 32 KiB CDFJ+ cartridge")
    machine = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    machine.mem_map(0, 0x10000)
    machine.mem_map(0x40000000, 0x2000)
    machine.mem_write(0, rom)
    stack, entry = struct.unpack_from("<II", rom, 0x17f4)
    count = 0

    def block(uc, address, size, user):
        nonlocal count
        count += size // 2  # ARM7TDMI Thumb instructions are 16 bits.

    machine.hook_add(UC_HOOK_BLOCK, block)

    def call(inputs):
        nonlocal count
        count = 0
        machine.mem_write(DATA, inputs)
        machine.reg_write(UC_ARM_REG_SP, stack)
        machine.reg_write(UC_ARM_REG_LR, RETURN | 1)
        machine.emu_start(entry, RETURN, count=200000)
        if machine.reg_read(UC_ARM_REG_PC) != RETURN:
            raise RuntimeError("Invalid CPU state")
        return count

    for frame in range(3160):
        first = call(bytes([int(frame == 0), 255, 255, 255]))
        second = call(b"\x02")
        x, y, angle, tick, mode = struct.unpack("<5i", machine.mem_read(GAME, 20))
        yield frame, first, second, x, y, angle, tick, mode


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("rom", type=Path, nargs="?", default=Path(__file__).resolve().parents[2] / "release/Hangar-FX.cdf")
    args = parser.parse_args()
    rows = list(measure(args.rom.read_bytes()))
    if rows[-1][-1] != 3:
        raise RuntimeError("Attract replay did not reach the exit")
    print("Frames:", len(rows), "modes:", dict(Counter(row[-1] for row in rows)))
    for label, get in [("first", lambda row: row[1]), ("second", lambda row: row[2]),
                       ("combined", lambda row: row[1] + row[2])]:
        values = [get(row) for row in rows]
        peak = max(rows, key=get)
        print(f"{label}: mean {statistics.mean(values):.1f}, peak {get(peak)} "
              f"at frame {peak[0]}, pose {peak[3:6]}, tick {peak[6]}")
    print("Final pose:", rows[-1][3:6])


if __name__ == "__main__":
    main()
