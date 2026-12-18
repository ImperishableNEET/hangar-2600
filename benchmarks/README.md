# Stella replay checks

The unified builders produced byte-identical ROMs to Stock 21818b9, DPC 38b1401 and FX 620a958. Checks used the Windows Stella libretro core, NTSC and the joystick replays in each source directory. The scanline check reads the serialized TIA state after each complete frame and excludes the initial partial frame.

| Edition | Command | Complete frames | Scanlines per frame |
| --- | --- | ---: | ---: |
| Stock | `python capture.py manual` | 2,999 | 262 |
| Stock | `python capture.py stress` | 34,654 | 262 |
| DPC | `python capture.py --manual` | 2,289 | 262 |
| DPC | `python capture.py --stress` | 2,289 | 262 |
| FX | `python capture.py manual --exit-check` | 3,159 | 262 |

Stock stress covers all 11,520 views. DPC stress checks turning, death and restart. The FX replay fires away from the plate, confirms play continues, then turns back and activates it. The state offsets depend on the core version. Stella’s default ARM timing omits processor execution cost. These runs do not measure physical cartridge performance.
