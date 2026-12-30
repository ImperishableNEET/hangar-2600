import ctypes as c
import os, sys, subprocess, wave
from pathlib import Path
from PIL import Image

root = Path(__file__).resolve().parents[2]
p = root / "media/fx"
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
rom = root / "release" / "Hangar-FX.cdf"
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
enc = None if "manual" in sys.argv or "--timing" in sys.argv else subprocess.Popen(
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
import struct
from collections import Counter

core.retro_serialize_size.restype = c.c_size_t
core.retro_serialize.argtypes = [c.c_void_p, c.c_size_t]
core.retro_serialize.restype = c.c_bool
core.retro_get_memory_data.argtypes = [c.c_uint]
core.retro_get_memory_data.restype = c.c_void_p
ram = (c.c_uint8 * 128).from_address(core.retro_get_memory_data(2))
manual = "manual" in sys.argv
if manual:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared"))
    from hangar import attract_inputs

    moves = attract_inputs()
    if "--exit-check" in sys.argv:
        # At the plate, face away, fire, then turn back and use it.
        moves[2745:2747] = bytes([255, 255])
        moves[2748:2812] = bytes([127]) * 64
        moves[2816:2818] = bytes([254, 254])
        moves[2824:2888] = bytes([191]) * 64
        moves[2892:2894] = bytes([254, 254])
counts = Counter()
buf = c.create_string_buffer(core.retro_serialize_size())
for frame in range(3160):
    if manual:
        buttons.clear()
        if frame == 60:
            buttons.add(0)
        if frame > 60:
            move = moves[frame - 60]
            buttons.update(
                b
                for mask, b in ((128, 7), (64, 6), (16, 4), (32, 5), (1, 0))
                if not move & mask
            )
    core.retro_run()
    assert core.retro_serialize(buf, len(buf))
    if frame:
        counts[struct.unpack_from("<I", buf, 279)[0]] += 1
    if manual and "--exit-check" in sys.argv and frame == 2880:
        assert list(ram[16:20]) == [239, 142, 176, 4] and ram[21] == 1
    if frame == 3000:
        print("Final position, heading, kills, health, mode, gate", list(ram[16:23]))
        assert ram[19] == 4 and ram[20] > 0 and ram[21] == 3
    if enc is None:
        continue
    screen = (
        last.resize((640, 480), Image.Resampling.NEAREST)
        if last
        else Image.new("RGB", (640, 480))
    )
    shots = {280: "hangar", 1750: "shutter", 2260: "crossing", 3032: "results"}
    if frame in shots:
        screen.save(p / (shots[frame] + ".png"))
    enc.stdin.write(screen.tobytes())
print("Complete frames", counts)
assert counts == {262: 3159}
if enc is None:
    core.retro_unload_game()
    core.retro_deinit()
    sys.exit(0)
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
        str(p / "Hangar-FX.mp4"),
    ],
    check=True,
)
core.retro_unload_game()
core.retro_deinit()
