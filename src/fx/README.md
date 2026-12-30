# Hangar 2600 FX

[All editions](../../README.md)

An experimental Doom E1M1 demake for an unmodified NTSC Atari 2600. This edition uses a 32 KiB CDFJ+ cartridge with an ARM coprocessor for real-time BSP rendering.

[**Play in your browser**](https://imperishableneet.github.io/hangar-2600/?edition=fx) · [Download ROM](../../release/Hangar-FX.cdf) · [Gameplay with sound](https://imperishableneet.github.io/hangar-2600/?edition=fx#video-heading)

Open the ROM in a recent Stella with CDFJ+ support. Press Fire to play, or wait about three seconds for the attract run. Move forward and backward with Up and Down, rotate with Left and Right, and tap Fire to shoot, open the steel shutter or activate the exit. Reset returns to the title.

The HUD reads health, shells, face, armor and kills from left to right. Take the green armor up the stairs, clear the two guards in sequence for six shells, cross the tan path, and defeat the last enemy before using the switch. FX uses a simplified encounter system with one visible actor at a time. Walls and doorway edges clip enemy sprites. A shot needs a clear line to the target center. Face the plate on the south wall and press Fire within reach to exit. The results show elapsed seconds (up to 999), kills and armor. “Entering Nuclear Plant” teases the next level. Only the hangar is playable.

| Title | Hangar |
|---|---|
| ![Title](../../media/fx/title.png) | ![Hangar](../../media/fx/hangar.png) |
| Armor stairs | Slime crossing |
| ![Armor](../../media/fx/armor.png) | ![Slime](../../media/fx/crossing.png) |

The HUD switches to a narrower sprite for the 10-row portrait. Watch for glances, blinks, a grin on armor pickup, recoil, pain and low-health shading.

[Steel shutter](../../media/fx/shutter.png) &middot; [Exit results](../../media/fx/results.png)

## Architecture

The host builds a BSP by splitting the existing Hangar wall segments, and exports the tree, trigonometry and reciprocal tables, collision cells, music and demonstration inputs. The ARM7TDMI walks the tree front to back during play, clips and projects the segments and fills 40 columns with interpolated reciprocal depth. It also handles floor sampling, actor projection, gameplay, sprite data and the original Breach Current III score. No pre-rendered view packets are stored. The joystick steps through 128 headings.

The renderer groups four consecutive rows into aligned 32-bit writes inside wall spans. At an unchanged camera pose it replays cached doorway spans, retaining the nearer occluder for actors. It rebuilds the cache on a change of position, heading or reset. The gate uses direct playfield masks for its two leaves. The console projects from a fixed location and uses the same wall and portal clipping as enemies. Amber lights blink beneath the blue screen. Dark jambs frame the steel lintels, and the crossing has a gold edge against green slime and gray walls.

The 6507 reads the controls, calls the ARM twice per frame and drives the TIA from cartridge data streams. The 96 logical rows are doubled over 192 active scanlines. Music and effects use the two TIA voices. The cartridge supplies processing and RAM, so physical play requires compatible CDFJ+ cartridge hardware.

## Build and test

The build imports the included ../shared/hangar.py for the map, attract controls and assembler utilities. Install py65, set LLVM_BIN to the Windows LLVM bin directory containing clang, ld.lld and llvm-objcopy, and run python make.py here. The current build uses Clang 20.1.8 with the ARM backend and loop unrolling disabled to fit the cartridge.

The capture script uses Pillow, FFmpeg and the Stella 8.0_pre libretro core. Set STELLA_CORE to the DLL path. Run python capture.py manual for a joystick-input replay or python capture.py to record attract mode. Run `python capture.py manual --exit-check` to verify that firing away from the plate leaves the game running and turning back allows the exit. The timing probe uses this core's serialization layout.

Both runs recorded 3,159 complete frames at 262 scanlines each and reached the exit with four kills and two health. A separate cycle-counting Stella build also passed the attract and joystick replays at 70 MHz and 60 MHz. The current attract replay peaked at 50,200 Thumb instructions in the cycle-counting model. The 60 MHz test retained at least 1,318 timer cycles of margin. See the [timing results](../../benchmarks/README.md#dpc-and-fx-visual-update) for the model and its limits. Physical cartridge timing and compatibility still need verification.

CDFJ+ driver v48 fragments come from the [Gamax Software template](https://github.com/Aganarr/CDFJplus-template/tree/4823c5842d8d6c902fee981e5790b80099afb247).

## Breach Current III

[Listen to the original TIA loop](../../media/fx/Breach-Current-III.m4a)

Sixteen bars at roughly 112.5 BPM. Muted low notes alternate with a ringing upper riff, a half-time break and an offbeat second section. The percussion shares its channel with weapon sounds. The score repeats after 2,048 NTSC frames, about 34 seconds. The solo recording comes from standing still at the start in Stella.
