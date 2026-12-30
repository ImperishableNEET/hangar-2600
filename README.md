# Hangar 2600

**How much Doom can you squeeze out of a 1977 Atari 2600?**

[**Play Stock**](https://imperishableneet.github.io/hangar-2600/) · [**Play DPC**](https://imperishableneet.github.io/hangar-2600/?edition=dpc) · [**Play FX**](https://imperishableneet.github.io/hangar-2600/?edition=fx) · [**Download all three**](https://github.com/ImperishableNEET/hangar-2600/releases/latest)

Hangar 2600 is an experimental raycaster and **Doom E1M1 Demake**. Three cartridges take on the same route, from the four pillars around the sunken blue carpet to the switch beyond the slime crossing. Each targets an unmodified NTSC console. What changes is how much work the cartridge does.

> “I'd rather play Doom on Atari!”
>
> — The Angry Video Game Nerd, [*Friday the 13th*](https://www.imdb.com/title/tt1245935/characters/nm3005544/), the line that inspired this project.

## Compare the three cartridges

| [Stock](src/stock/) | [DPC](src/dpc/) | [FX](src/fx/) |
| --- | --- | --- |
| [![Stock hangar](media/stock/starting-room.png)](https://imperishableneet.github.io/hangar-2600/) | [![DPC hangar](media/dpc/hangar.png)](https://imperishableneet.github.io/hangar-2600/?edition=dpc) | [![FX hangar](media/fx/hangar.png)](https://imperishableneet.github.io/hangar-2600/?edition=fx) |
| ![Stock crossing](media/stock/slime-crossing.png) | ![DPC crossing](media/dpc/crossing.png) | ![FX crossing](media/fx/crossing.png) |
| ![Stock results](media/stock/results.png) | ![DPC results](media/dpc/results.png) | ![FX results](media/fx/results.png) |
| [Watch Stock](https://imperishableneet.github.io/hangar-2600/#video-heading) | [Watch DPC](https://imperishableneet.github.io/hangar-2600/?edition=dpc#video-heading) | [Watch FX](https://imperishableneet.github.io/hangar-2600/?edition=fx#video-heading) |
| [512 KiB 3F ROM](release/Hangar-2600.3f) | [10 KiB DPC ROM](release/Hangar-DPC.dpc) | [32 KiB CDFJ+ ROM](release/Hangar-FX.cdf) |

**Stock** stores 11,520 precomputed views in a bank-switched cartridge. The 6507 draws 32 strips with 64 headings and uses no extra RAM or coprocessor. Nearby wall seams follow the map. Shared and overlapping records store all 11,520 views in 446,442 bytes of packed records plus 5,760 bytes for console placement.

**DPC** fits the route into 10 KiB using the data fetchers of a 1984 cartridge design. The view changes across 44 cells, with 16 strips and 64 headings. The outer five columns on each side use a perspective correction. The worst view now has six incorrect height bands, down from eight.

**FX** uses a cartridge ARM7TDMI to walk the BSP tree during play. It draws 40 columns across 96 logical rows and doubles the turning resolution to 128 headings. Doorways clip enemy sprites and block shots aimed through a post. The renderer reuses the BSP projection while the camera is still. The current attract run peaks at 50,200 Thumb instructions in the cycle-counting Stella model. Both the 60 MHz and 70 MHz tests held at 262 scanlines per frame.

[Current Stella timing results](benchmarks/README.md#dpc-and-fx-visual-update) · [Earlier FX doorway cache comparison](benchmarks/fx-doorway-cost.png)

## Play

Select **Play with sound**, then press **Space** or tap **Fire**. Use the arrows, WASD or the touch controls to move and turn. Fire shoots and activates switches. On an Atari, use the left joystick and its button. Leave the title screen idle for a demonstration.

The browser defaults to *Breach Current III*. To use your own Doom WAD, open **Use music from your Doom WAD** before starting. The browser converts the music locally and remembers the converted notes and your soundtrack choice. **Clear** removes the saved notes. The WAD stays on your device.

The three games have different encounters and pickups. See the [Stock](src/stock/), [DPC](src/dpc/) and [FX](src/fx/) guides for their routes and build instructions. “Entering Nuclear Plant” is a teaser. Only the hangar is playable.

## Build and verification

Install `py65` and run the builder from the corresponding source directory. Each writes to [release/](release/). The builders share [map, BSP, font and assembler code](src/shared/hangar.py).

| Directory | Build | Stella replay |
| --- | --- | --- |
| `src/stock` | `python build.py` | `python capture.py manual` |
| `src/dpc` | `python build_dpc.py` | `python capture.py --manual` |
| `src/fx` | `python make.py` | `python capture.py manual --exit-check` |

FX also needs an ARM-capable LLVM toolchain. Captures need Pillow, FFmpeg and the Stella libretro DLL specified by `STELLA_CORE`. Run `python capture.py` in an edition directory to refresh its movie in [media/](media/).

[Stella replay results](benchmarks/README.md) include [FX timing tests](benchmarks/README.md#fx-cycle-aware-tests). With ARM cycles enabled, both tested clock profiles held 262 scanlines per frame. Physical cartridge timing remains unverified.

Serve the repository root with `python -m http.server 8000 --bind 127.0.0.1` and choose [Stock](http://127.0.0.1:8000/), [DPC](http://127.0.0.1:8000/?edition=dpc) or [FX](http://127.0.0.1:8000/?edition=fx) for local play.

## Licensing

The [MIT License](LICENSES/MIT.txt) covers original Hangar 2600 source code and build tools in `src/` and the original site code in `index.html`, `web/edition.js`, and `web/play.css`. This grant applies to original code only, including in files that also contain level data or assets.

- The E1M1 layout and its adaptation in the source and ROMs are outside the MIT grant. The original soundtrack, artwork, and captures are also outside this code license.
- The Stella browser build and `web/play.js` retain their GNU GPL v2 terms. The [Stella source archive](web/stella/stella-source.zip) includes the corresponding source, license, and build instructions.
- The [CDFJ+ v48 driver fragments](src/fx/driver/) are third-party binaries. The MIT grant excludes these fragments, including the copies embedded in the FX ROM. Redistribution terms for this driver revision have not been verified.

## Credits

- Doom and E1M1 — id Software.
- [Breach Current III](media/fx/Breach-Current-III.m4a) — original two-voice TIA soundtrack.
- [Stella](https://github.com/stella-emu/stella/tree/6c074b814c5f02e87dcd4f77f2df0c3c023a4e60) — [WebAssembly emulator source, GPL license and build instructions](web/stella/stella-source.zip).
- CDFJ+ driver v48 fragments — [Gamax Software template](https://github.com/Aganarr/CDFJplus-template/tree/4823c5842d8d6c902fee981e5790b80099afb247).
