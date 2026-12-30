# Stella replay checks

## Original unified release

The unified builders produced byte-identical ROMs to Stock 21818b9, DPC 38b1401 and FX 620a958. Checks used the Windows Stella libretro core, NTSC and the joystick replays in each source directory. The scanline check reads the serialized TIA state after each complete frame and excludes the initial partial frame.

| Edition | Command | Complete frames | Scanlines per frame |
| --- | --- | ---: | ---: |
| Stock | `python capture.py manual` | 2,999 | 262 |
| Stock | `python capture.py stress` | 34,654 | 262 |
| DPC | `python capture.py --manual` | 2,289 | 262 |
| DPC | `python capture.py --stress` | 2,289 | 262 |
| FX | `python capture.py manual --exit-check` | 3,159 | 262 |

Stock stress covers all 11,520 views. DPC stress checks turning, death and restart. The FX replay fires away from the plate, confirms play continues, then turns back and activates it. The state offsets depend on the core version. Stella’s default ARM timing omits processor execution cost. These runs do not measure physical cartridge performance.


## Renderer revision

The same Stella 8.0_pre manual and stress checks in the table above passed at 262 scanlines per complete frame. Attract captures also passed for Stock (3,459 frames), DPC (2,289) and FX (3,159).

- Stock shares 599 duplicate 41-byte records within the same bank and pointer high byte. This leaves 24,559 bytes in scattered slots. The builder checks every reconstructed view. Nearby wall seams are baked into the alternating shade masks.
- DPC uses three bits for seven radial distance classes. The 6507 decodes the three bitplanes eight columns at a time. Against the forward-distance reference, wall-band mismatches fell from 3,406 to 1,350 across 44 cells, 64 headings and 16 columns. The inner and outer groups use representative angles of zero and 33.75 degrees.
- FX groups adjacent equal wall spans and reuses the static BSP projection for a stationary camera. Portals and actors still update each frame. In the doorway test at (126, 104), heading 8, the post clipped the enemy from 72 to 15 lit sprite bits and blocked the shot.

Run `python benchmark.py` from `src/fx` with Unicorn 2 installed to replay both cartridge calls for 3,160 frames. The script counts executed 16-bit Thumb instruction words by basic block. It models the driver inputs and cartridge RAM. These counts exclude the driver, bus wait states and physical ARM timing.

| FX attract route | Original | Revised |
| --- | ---: | ---: |
| Mean instruction words per frame | 35,375.8 | 30,801.6 |
| Peak combined instruction words | 51,164 | 51,944 |
| Peak first call | 33,387 | 33,389 |
| Peak second call | 27,455 | 27,659 |

The peak moved from frame 378 to 379 at the starting pillars. A horizontal floor pass raised the peak to 63,060 in an intermediate build, so the final build retains column-based floor sampling.


## FX cycle-aware tests

The optimized FX build uses prepacked TIA rows for static lettering, a dedicated digit renderer, and a separate floor routine. The carpet test checks the two endpoints of each visible column. A column entirely inside or outside the rectangle needs no per-sample checks. The last sample depends on scanline parity.

| Attract replay, Unicorn 2.1.4 | v1.2.0 | Optimized |
| --- | ---: | ---: |
| Mean Thumb instruction words per frame | 30,801.6 | 23,420.9 |
| Peak combined | 51,944 | 46,009 |
| Peak first call | 33,387 | 23,880 |
| Peak second call | 27,659 | 24,088 |

The newer peak occurs at frame 1,467, pose (90, 88), heading 0. A separate Thumbulator sweep tested 178 open cell centers at all 128 headings, with the gate open and the appropriate encounter active. Peak combined instructions fell from 53,376 to 48,592 across 22,784 poses. The sweep samples camera positions and does not cover all possible gameplay states.

### Console timing

Run `python benchmarks/fx_timing.py` on Windows with Python 3.11, Pillow and MinGW GCC 13.2 on PATH. The script builds a temporary core from the included source and runs both routes at both clock settings. The `--core` option reuses an already instrumented DLL.

The local test used Stella 8.0_pre build 8005 from the included source archive. It enabled Thumbulator cycle counting and charged each CDFJ+ call to the 6507 via CartridgeARM::updateCycles, with MAM mode 2 and the developer cycle factor of 1.05. The two profiles were LPC2101–3 at 70 MHz and LPC2104–6 at 60 MHz. Both ran the attract route and the manual exit check with 3,159 complete frames per run, all at 262 scanlines. The manual replay matched all 3,159 video frame hashes from the previous ROM.

| Model | Peak ARM cost in 6507 cycles, overscan / blanking | Minimum remaining 6507 cycles at first INTIM read, overscan / blanking |
| --- | ---: | ---: |
| 70 MHz | 867 / 848 | 1,464 / 1,394 |
| 60 MHz | 960 / 940 | 1,372 / 1,318 |

The first timer covers overscan and the second covers vertical blanking. The margins use the actual first INTIM poll after the 6507 setup work, measured relative to the TIM64T write. No timer underflow was observed. The 70 MHz Stella attract peak fell from 51,934 to 46,046 instructions. The separate Unicorn harness starts its inputs directly at the ARM entry point, so its counts differ slightly from the full console trace.

NTSC at 1,193,181.67 cycles per second and 76 cycles per line gives about 59.92 frames per second at 262 lines. This is a timing estimate for an unmodified NTSC console with a compatible 32 KiB CDFJ+ cartridge. Physical testing remains outstanding.
