from pathlib import Path
import sys, struct, subprocess, os

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared"))
import hangar as old
from py65.assembler import Assembler
from py65.devices.mpu6502 import MPU
from py65.utils.addressing import AddressParser

asm = Assembler(MPU(), AddressParser(radix=10))


def driver(i):
    return Path(f"driver/cdfjplus48_p{i}.bin").read_bytes()


rom = bytearray(32768)
rom[:2048] = (
    driver(1)
    + bytes([169])
    + driver(2)
    + bytes([169])
    + driver(3)
    + bytes([200])
    + driver(4)
)
assert len(rom) == 32768
code = """
    sei
    cld
    ldx #255
    txs
    lda #0
clear:
    sta $00,x
    dex
    bne clear
    sta $fff2
    lda #1
    sta $80
prepare:
    lda #37
    sta $0296
    lda #0
    sta $fff1
    sta $fff1
    lda $80
    sta $fff0
    lda $0280
    sta $fff0
    lda $0c
    sta $fff0
    lda $0282
    sta $fff0
    lda #255
    sta $fff3
    lda #0
    sta $80
overscan:
    lda $0284
    bne overscan
    sta $02
frame:
    lda #2
    sta $01
    sta $00
    sta $02
    sta $02
    sta $02
    lda #0
    sta $00
    lda #42
    sta $0296
    lda #0
    sta $fff1
    sta $fff1
    lda #2
    sta $fff0
    lda #255
    sta $fff3
"""
for i in range(7):
    code += f"    lda #{219+i}\n    sta ${144+i:02x}\n"
for i in range(6):
    code += f"    lda #{212+i}\n    sta ${21+i:02x}\n"
code += """
    lda #5
    sta $04
    lda #7
    sta $05
    sta $2b
    lda #218
    jsr position
    sta $02
    sta $2a
    sta $2b
    lda #68
    ldx #1
    jsr place
    sta $02
    sta $2a
    sta $2b
    ldy #5
wait:
    lda $0284
    bne wait
    ldx #168
    sta $02
    sta $01
line:
"""
for i, reg in enumerate([13, 14, 15, 8, 9, 27, 28, 13, 14, 15, 6, 7]):
    if i == 7:
        code += "    nop\n"
    code += f"    lda #{200+i}\n    sta ${reg:02x}\n"
code += """
    sta $02
    dex
    bne line
    sty $05
    ldx #24
hud:
"""
for i, reg in enumerate([13, 14, 15, 8, 9, 27, 28, 13, 14, 15, 6, 7]):
    if i == 7:
        code += "    nop\n"
    code += f"    lda #{200+i}\n    sta ${reg:02x}\n"
code += """
    sta $02
    dex
    bne hud
    lda #2
    sta $01
    sta $02
    jmp prepare
position:
    ldx #0
place:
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
"""
kernel = old.orb_routine(asm, 0xF000, code)
rom[2048 : 2048 + len(kernel)] = kernel
struct.pack_into("<IIHH", rom, 0x17F4, 0x40001FDC, 0x1801, 0xF000, 0xF000)
exec(Path("data.py").read_text())
llvm = Path(os.environ["LLVM_BIN"])


def run(name, *args):
    subprocess.run([str(llvm / (name + ".exe")), *args], check=True)


run(
    "clang",
    "--target=arm-none-eabi",
    "-mcpu=arm7tdmi",
    "-mthumb",
    "-ffreestanding",
    "-O2",
    "-fno-unroll-loops",
    "-c",
    "engine.c",
    "-o",
    "engine.o",
)
run("ld.lld", "-T", "fx.ld", "engine.o", "-o", "fx.elf")
run("llvm-objcopy", "-O", "binary", "fx.elf", "arm.bin")
arm = Path("arm.bin").read_bytes()
print("6507", len(kernel), "ARM", len(arm))
assert len(arm) <= len(rom) - 6144
rom[6144 : 6144 + len(arm)] = arm
(Path(__file__).resolve().parents[2] / "release/Hangar-FX.cdf").write_bytes(rom)
