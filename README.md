# Hangar 2600 FX

**Hangar editions**  [Stock](https://github.com/ImperishableNEET/hangar-2600) &middot; [DPC (1984 hardware)](https://github.com/ImperishableNEET/hangar-2600-dpc) &middot; **FX (ARM)**

An experimental Doom E1M1 demake for an unmodified NTSC Atari 2600. This edition uses a 32 KiB CDFJ+ cartridge with an ARM coprocessor for real-time BSP rendering.

[**Play in your browser**](https://imperishableneet.github.io/hangar-2600-fx/) &middot; [Download the release](https://github.com/ImperishableNEET/hangar-2600-fx/releases/latest) &middot; [Stella capture with sound](Hangar-FX.mp4) &middot; [CDFJ+ ROM](Hangar-FX.cdf)

Open the ROM in a recent Stella with CDFJ+ support. Press Fire to play, or wait about three seconds for the attract run. Move forward and backward with Up and Down, rotate with Left and Right, and tap Fire to shoot, open the blue shutter or activate the exit. Reset returns to the title.

The HUD reads health, shells, face, armor and kills from left to right. Take the green armor up the stairs, clear the two guards in sequence for six shells, cross the tan path, and defeat the last enemy before using the switch. FX uses a simplified encounter system with one visible actor at a time. Walls hide enemies when their center falls behind the projected wall. Face the plate on the south wall and press Fire within reach to exit. The results show elapsed seconds (up to 999), kills and armor. “Entering Nuclear Plant” teases the next level. Only the hangar is playable.

| Title | Hangar |
|---|---|
| ![Title](title.png) | ![Hangar](hangar.png) |
| Armor stairs | Slime crossing |
| ![Armor](armor.png) | ![Slime](crossing.png) |

The HUD switches to a narrower sprite for the 10-row portrait. Watch for glances, blinks, a grin on armor pickup, recoil, pain and low-health shading.

[Blue shutter](shutter.png) &middot; [Exit results](results.png)

## Architecture

The host builds a BSP by splitting the existing Hangar wall segments, and exports the tree, trigonometry and reciprocal tables, collision cells, music and demonstration inputs. The ARM7TDMI walks the tree front to back during play, clips and projects the segments and fills 40 columns with interpolated reciprocal depth. It also handles floor sampling, actor projection, gameplay, sprite data and the original Breach Current III score. No pre-rendered view packets are stored. The joystick steps through 128 headings.

The renderer groups four consecutive rows into aligned 32-bit writes inside wall spans. The gate uses direct playfield masks for its two leaves.

The 6507 reads the controls, calls the ARM twice per frame and drives the TIA from cartridge data streams. The 96 logical rows are doubled over 192 active scanlines. Music and effects use the two TIA voices. The cartridge supplies processing and RAM, so physical play requires compatible CDFJ+ cartridge hardware.

## Build and test

The build imports the included shared/build.py for the map, attract controls and assembler utilities. Install py65, set LLVM_BIN to the Windows LLVM bin directory containing clang, ld.lld and llvm-objcopy, and run python make.py here. The reference build uses Android NDK Clang 12.0.8 (7714059) with the ARM backend.

The capture script uses Pillow, FFmpeg and the Stella 8.0_pre libretro core. Set STELLA_CORE to the DLL path. Run python capture.py . manual for a joystick-input replay or python capture.py . to record attract mode. Run `python capture.py . manual --exit-check` to verify that firing away from the plate leaves the game running and turning back allows the exit. The timing probe uses this core's serialization layout.

Both runs recorded 3,159 complete frames at 262 scanlines each and reached the exit with four kills and two health. Stella's default ARM timing omits processor execution cost. Physical cartridge timing and compatibility still need verification.

CDFJ+ driver v48 fragments come from the [Gamax Software template](https://github.com/Aganarr/CDFJplus-template/tree/4823c5842d8d6c902fee981e5790b80099afb247).

## Breach Current III

[Listen to the original TIA loop](Breach-Current-III.m4a)

Sixteen bars at roughly 112.5 BPM. Muted low notes alternate with a ringing upper riff, a half-time break and an offbeat second section. The percussion shares its channel with weapon sounds. The score repeats after 2,048 NTSC frames, about 34 seconds. The solo recording comes from standing still at the start in Stella.

## Browser play

Select **Play with sound**, then press Space or tap Fire. Move and turn using the arrow keys, WASD or the touch pad. Pause, mute and reset are available below the game.

The browser runs the same downloadable cartridge through a local WebAssembly build of [Stella](https://github.com/stella-emu/stella/tree/6c074b814c5f02e87dcd4f77f2df0c3c023a4e60). [Emulator source, GPL license and build instructions](stella-source.zip). To run locally, serve this folder with `python -m http.server 8000 --bind 127.0.0.1` and open http://127.0.0.1:8000/.
