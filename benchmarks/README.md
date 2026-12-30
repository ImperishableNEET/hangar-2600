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
