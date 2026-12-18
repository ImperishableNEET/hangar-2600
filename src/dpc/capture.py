import ctypes as c
import os, sys, subprocess, wave
from pathlib import Path
from PIL import Image

root = Path(__file__).resolve().parents[2]
p = root / "media/dpc"
core = c.CDLL(os.environ["STELLA_CORE"])


class Game(c.Structure):
    _fields_ = [
        ("path", c.c_char_p),
        ("data", c.c_void_p),
        ("size", c.c_size_t),
        ("meta", c.c_char_p),
    ]


class AV(c.Structure):
    _fields_ = [
        ("base_width", c.c_uint),
        ("base_height", c.c_uint),
        ("max_width", c.c_uint),
        ("max_height", c.c_uint),
        ("aspect", c.c_float),
        ("fps", c.c_double),
        ("sample_rate", c.c_double),
    ]


keep = []


def bind(name, restype, *argtypes):
    def deco(fn):
        cb = c.CFUNCTYPE(restype, *argtypes)(fn)
        keep.append(cb)
        setter = getattr(core, "retro_set_" + name)
        setter.argtypes = [type(cb)]
        setter(cb)
        return fn

    return deco


fmt = 0


@bind("environment", c.c_bool, c.c_uint, c.c_void_p)
def env(cmd, data):
    global fmt
    if cmd == 10:
        fmt = c.cast(data, c.POINTER(c.c_int))[0]
        return True
    if cmd in (3, 17, 47, 51):
        c.cast(data, c.POINTER(c.c_bool))[0] = cmd == 3
        return True
    return False


last = None


@bind("video_refresh", None, c.c_void_p, c.c_uint, c.c_uint, c.c_size_t)
def video(data, w, h, pitch):
    global last
    if data:
        raw = c.string_at(data, pitch * h)
        if fmt == 1:
            last = Image.frombytes("RGB", (w, h), raw, "raw", "BGRX", pitch, 1)
        else:
            last = Image.new("RGB", (w, h))
            pixels = []
            for y in range(h):
                row = raw[y * pitch : y * pitch + 2 * w]
                for i in range(0, len(row), 2):
                    n = row[i] | row[i + 1] << 8
                    pixels.append(
                        (
                            ((n >> (11 if fmt == 2 else 10)) & 31) * 255 // 31,
                            ((n >> 5) & (63 if fmt == 2 else 31))
                            * 255
                            // (63 if fmt == 2 else 31),
                            (n & 31) * 255 // 31,
                        )
                    )
            last.putdata(pixels)


audio = bytearray()


@bind("audio_sample", None, c.c_int16, c.c_int16)
def sample(l, r):
    audio.extend(
        int(l).to_bytes(2, "little", signed=True)
        + int(r).to_bytes(2, "little", signed=True)
    )


@bind("audio_sample_batch", c.c_size_t, c.c_void_p, c.c_size_t)
def batch(data, n):
    audio.extend(c.string_at(data, n * 4))
    return n


@bind("input_poll", None)
def poll():
    pass


buttons = set()


@bind("input_state", c.c_int16, c.c_uint, c.c_uint, c.c_uint, c.c_uint)
def state(port, device, index, key):
    if port or device != 1:
        return 0
    return sum(1 << i for i in buttons) if key == 256 else int(key in buttons)


core.retro_init()
rom = root / "release" / "Hangar-DPC.dpc"
data = c.create_string_buffer(rom.read_bytes())
game = Game(os.fsencode(rom), c.cast(data, c.c_void_p), rom.stat().st_size, None)
core.retro_load_game.argtypes = [c.POINTER(Game)]
core.retro_load_game.restype = c.c_bool
assert core.retro_load_game(c.byref(game))
av = AV()
core.retro_get_system_av_info(c.byref(av))
print("Stella", av.fps, av.sample_rate, fmt, flush=True)
from tempfile import TemporaryDirectory

work = TemporaryDirectory()
silent = Path(work.name) / "picture.mp4"
wav = Path(work.name) / "tia.wav"
ff = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
stress = "--stress" in sys.argv
manual = "--manual" in sys.argv or stress
moves = rom.read_bytes()[0xD00:0xF00]
enc = (
    None
    if manual
    else subprocess.Popen(
        ff
        + [
            "-f",
            "rawvideo",
            "-pixel_format",
            "rgb24",
            "-video_size",
            "640x480",
            "-framerate",
            str(av.fps),
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "18",
            str(silent),
        ],
        stdin=subprocess.PIPE,
    )
)

import struct
from collections import Counter

core.retro_serialize_size.restype = c.c_size_t
core.retro_serialize.argtypes = [c.c_void_p, c.c_size_t]
core.retro_serialize.restype = c.c_bool
core.retro_get_memory_data.argtypes = [c.c_uint]
core.retro_get_memory_data.restype = c.c_void_p
ram = (c.c_uint8 * 128).from_address(core.retro_get_memory_data(2))
counts = Counter()
buf = c.create_string_buffer(core.retro_serialize_size())
headings = set()
modes = set()
for frame in range(2290):
    buttons.clear()
    if stress:
        if frame in (60, 1200, 1240):
            buttons.add(0)
        if 64 <= frame < 320:
            buttons.add(7)
        if 320 <= frame < 360:
            buttons.add(4)
        if 1280 <= frame < 2100:
            buttons.add(6)
            buttons.add(4)
            if frame % 13 == 0:
                buttons.add(0)
    elif manual:
        if frame == 60:
            buttons.add(0)
        if frame > 60 and (frame - 60) // 4 < 512:
            move = moves[(frame - 60) // 4]
            buttons.update(
                b
                for mask, b in ((128, 7), (64, 6), (16, 4), (32, 5), (1, 0))
                if not move & mask
            )
    core.retro_run()
    headings.add(ram[2])
    modes.add(ram[3])
    if stress and frame in (1100, 1245):
        assert ram[3] == (4 if frame == 1100 else 1)
        if frame == 1100:
            last.resize((640, 480), Image.Resampling.NEAREST).save(p / "game-over.png")
    if enc:
        screen = (
            last.resize((640, 480), Image.Resampling.NEAREST)
            if last
            else Image.new("RGB", (640, 480))
        )
        shots = {
            20: "title",
            270: "hangar",
            715: "armor",
            1170: "guard",
            1480: "crossing",
            1820: "dark",
            2000: "switch",
            2100: "results",
        }
        if frame in shots:
            screen.save(p / (shots[frame] + ".png"))
        enc.stdin.write(screen.tobytes())
    assert core.retro_serialize(buf, len(buf))
    if frame:
        counts[struct.unpack_from("<I", buf, 279)[0]] += 1
    if frame % 100 == 20:
        print(frame, list(ram[:5]), list(ram[12:15]))
print(counts)
result = ram[3], ram[13]
if manual:
    core.retro_unload_game()
    core.retro_deinit()
    assert counts == {262: 2289}
    if stress:
        print("headings", len(headings), "modes", modes)
        assert len(headings) == 64 and 4 in modes
        sys.exit(0)
    sys.exit(0 if result == (3, 3) else 1)
enc.stdin.close()
assert enc.wait() == 0
with wave.open(str(wav), "wb") as f:
    f.setparams((2, 2, round(av.sample_rate), 0, "NONE", "not compressed"))
    f.writeframes(audio)
print("Captured audio samples", len(audio) // 4)
subprocess.run(
    ff
    + [
        "-i",
        str(silent),
        "-i",
        str(wav),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-shortest",
        "-movflags",
        "+faststart",
        str(p / "Hangar-DPC.mp4"),
    ],
    check=True,
)
core.retro_unload_game()
core.retro_deinit()

assert counts == {262: 2289} and result == (3, 3)
