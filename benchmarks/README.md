# Stella replay checks

## DPC and FX visual update

The current builds add consoles, doorway trim and brighter walkway edges. Stella 8.0_pre build 8005 reported **262 scanlines on every complete frame** in the following runs. These are emulator measurements.

| Edition | Replay | Complete frames | Result |
| --- | --- | ---: | --- |
| DPC | Attract | 2,289 | Exit, three kills |
| DPC | Manual | 2,289 | Exit, three kills |
| DPC | Stress | 2,289 | All 64 headings, death and restart |
| FX | Attract and manual exit check | 3,159 each | Exit, four kills and two health |

The DPC checks use `src/dpc/capture.py` with no arguments, `--manual` and `--stress`. The FX measurements use `benchmarks/fx_timing.py` with the [cycle-counting setup below](#console-timing). Both clock profiles passed both routes without a RIOT timer underflow. The margins are the minimum remaining 6507 cycles at the first INTIM read.

| FX model | Replay | Peak Thumb instructions per frame | Overscan margin | Vertical blank margin |
| --- | --- | ---: | ---: | ---: |
| 70 MHz | Attract | 50,200 | 1,474 | 1,394 |
| 70 MHz | Manual exit check | 50,178 | 1,475 | 1,394 |
| 60 MHz | Attract | 50,200 | 1,378 | 1,318 |
| 60 MHz | Manual exit check | 50,178 | 1,378 | 1,318 |

The FX build uses Clang 20.1.8 with loop unrolling disabled. The previous attract peak was 46,201 instructions in the separate Unicorn harness. Running that harness on the new ROM gives 50,174, up 8.6%. The compiler and renderer both changed.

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


## View packing, DPC projection and FX portal cache

Comparison against v1.2.1 (5c53d82). These changes keep the three cartridge sizes fixed.

- **Stock** stores 443,434 bytes of view data instead of 447,761. A bounded subset search overlaps record ends within the same bank and high-byte group, saving another 4,327 bytes. Every one of the 11,520 decoded records matched the old ROM. The savings are distributed across the banks.
- **DPC** widens the outer correction from four columns on each side to five. A py65 run of the actual decoder from $F093 to $F0EF took 1,535 cycles for each of 2,816 views, before and after. Against the forward-distance reference, the total number of incorrect height bands fell from 1,350 to 1,250 out of 45,056. The worst view improved from eight errors to six. Of the 2,816 views, 277 improved, 206 got worse and 2,333 tied.
- **FX** caches up to 80 projected spans from two doorways. An empty span is skipped, including lintels whose endpoint falls above the screen. The nearest depth for actor clipping is retained separately. A direct cartridge comparison matched every gameplay state and output stream over 16,384 transition frames at 16 positions and 128 headings, including repeated poses, fire and turns.

![FX instruction counts over the attract replay](fx-doorway-cost.png)

| FX, direct Thumbulator replay | v1.2.1 | Doorway cache |
| --- | ---: | ---: |
| Mean instructions, all 3,160 frames | 23,420.9 | 22,429.0 |
| Mean, 1,243 still gameplay frames in doorway range | 24,203.2 | 21,670.7 |
| Mean, 436 moving or turning gameplay frames | 32,800.2 | 32,877.0 |
| Peak, frame 1,467 | 46,009 | 46,201 |
| Peak, 22,784-pose sweep | 48,592 | 48,609 |

The stationary subset uses unchanged position and heading between consecutive gameplay frames and a world x coordinate between 63 and 178, exclusive. The cache improves the average while adding a small cost on moving frames. The worst pose in the sweep remains (220, 108), heading 136.


The full Stella console trace includes the 6507 setup and charges the ARM work to the console. The attract peak rose from 46,046 to 46,238 instructions. At 70 MHz the shortest margins at the overscan and vertical-blank timer polls were 1,469 and 1,394 console cycles. At 60 MHz they were 1,375 and 1,318. Both clock profiles completed the attract and manual exit-check routes with all 3,159 complete frames at 262 scanlines. These are emulator results.


### Frame comparison

The full Stella suite compared these builds against v1.2.1. Stock matched every RGB frame in the attract, manual and stress routes (41,112 frames). The only RAM difference was the view pointer's low byte. FX matched all 12,636 RGB frames across both routes and clock settings. Its RAM differences were confined to offsets 16–22 during the initial title sequence, before the gameplay traces matched.

DPC passed the attract, manual and stress routes, all 64 headings, death and restart. The corrected projection changed 276 attract frames, 276 manual frames and 814 stress frames out of 2,289 per run. The updated guard and crossing screenshots show changes within the two corrected screen columns.
