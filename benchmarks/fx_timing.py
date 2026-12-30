"""Reproduce FX console timing with the Stella source shipped by Hangar.

Windows, Python 3.11, MinGW g++/gcc and Pillow. Run from any directory.
The temporary build charges Thumbulator cycles to the console and records
the first RIOT timer read after each ARM call. No installed core is changed.
"""
import argparse
import ast
import concurrent.futures
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def replace(path, before, after):
    source = path.read_text(encoding="utf8")
    if source.count(before) != 1:
        raise ValueError(f"Unexpected Stella source in {path.name}")
    path.write_text(source.replace(before, after), encoding="utf8")


def build_core(work):
    with zipfile.ZipFile(ROOT / "web/stella/stella-source.zip") as archive:
        archive.extractall(work)
    core = work / "src/emucore"
    folder = work / "src/os/libretro"
    # The archive has a web build recipe with the exact source list.
    recipe = ast.parse((folder / "build_web.py").read_text(encoding="utf8"))
    lists = {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in recipe.body if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name) and node.targets[0].id in ("src", "inc")
    }
    replace(core / "CartARM.cxx", "myIncCycles = false;", """myIncCycles = true;
    myThumbEmulator->setMamMode(Thumbulator::MamModeType::mode2);
    myThumbEmulator->cycleFactor(1.05);""")
    replace(core / "CartARM.cxx", "enableCycleCount(devSettings);", "enableCycleCount(true);")
    replace(core / "CartARM.cxx", "myThumbEmulator->setChipType();", """myThumbEmulator->setChipType(
      std::getenv("FX_60") ? Thumbulator::ChipType::LPC2104 : Thumbulator::ChipType::LPC2101);""")
    replace(core / "CartCDF.cxx", "        updateCycles(cycles);", r"""        std::fprintf(stderr, "ARM %u %u %u %u\n", myThumbEmulator->stats().instructions,
          myThumbEmulator->cycles(), cycles, mySystem->cycles());
        updateCycles(cycles);""")
    replace(core / "M6532.cxx", "      // Timer Flag is always cleared when accessing INTIM", r"""      static uInt64 previous = ~uInt64(0);
      if (mySetTimerCycle != previous) {
        previous = mySetTimerCycle;
        std::fprintf(stderr, "WAIT %u %u %u %u %u\n", myOutTimer[2], myTimer, mySubTimer,
          U32(mySystem->cycles() - mySetTimerCycle), U32(myInterruptFlag & TimerBit));
      }
      // Timer Flag is always cleared when accessing INTIM""")
    flags = ["-O1", "-DNDEBUG", "-DTHUMB_CYCLE_COUNT", "-D__WIN32__", "-D__LIB_RETRO__",
             "-DSOUND_SUPPORT", "-DZIP_SUPPORT", "-DHAVE_STDINT_H", "-DHAVE_STRINGS_H"]

    def compile_unit(source):
        cpp = source.endswith(".cxx")
        command = ["g++", "-std=c++23", "-fno-rtti"] if cpp else ["gcc"]
        obj = source + ".wo"
        subprocess.run([*command, *lists["inc"], *flags, "-c", source, "-o", obj],
                       cwd=folder, check=True)
        return obj

    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        objects = list(pool.map(compile_unit, lists["src"]))
    (folder / "objects.rsp").write_text(" ".join(objects))
    dll = work / "stella_timing.dll"
    subprocess.run(["g++", "-shared", "@objects.rsp", "-static", "-o", str(dll),
                    "-lws2_32", "-lwinmm", "-lole32", "-luuid"], cwd=folder, check=True)
    return dll


def check(dll, mhz, manual):
    env = dict(os.environ, STELLA_CORE=str(dll), FX_LOG="1")
    if mhz == 60:
        env["FX_60"] = "1"
    else:
        env.pop("FX_60", None)
    args = [sys.executable, "capture.py", "--timing"]
    if manual:
        args.extend(["manual", "--exit-check"])
    run = subprocess.run(args,
                         cwd=ROOT / "src/fx", env=env, capture_output=True, text=True)
    if run.returncode:
        raise RuntimeError(run.stdout[-500:] + run.stderr[-500:])
    calls = [tuple(map(int, row)) for row in re.findall(r"ARM (\d+) (\d+) (\d+) (\d+)", run.stderr)]
    waits = [tuple(map(int, row)) for row in re.findall(r"WAIT (\d+) (\d+) (\d+) (\d+) (\d+)", run.stderr)]
    if len(calls) != len(waits) or len(calls) < 6320 or any(row[4] for row in waits):
        raise RuntimeError("Incomplete trace or RIOT timer underflow")
    peak = max(a[0] + b[0] for a, b in zip(calls[::2], calls[1::2]))
    margins = [min(t * 64 - r[3] - 1 for r in waits if r[0] == t) for t in (37, 42)]
    print(mhz, "MHz", "manual" if manual else "attract", "peak instructions", peak,
          "minimum timer margins", margins, "6507 cycles")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--core", type=Path, help="Reuse a previously instrumented core")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="hangar-fx-") as folder:
        dll = args.core.resolve() if args.core else build_core(Path(folder))
        for clock in (70, 60):
            for manual in (False, True):
                check(dll, clock, manual)
