# Hangar 2600 DPC

**Hangar editions**  [Stock](https://github.com/ImperishableNEET/hangar-2600) &middot; **DPC (1984 hardware)** &middot; [FX (ARM)](https://github.com/ImperishableNEET/hangar-2600-fx)

An experimental Doom E1M1 demake for an unmodified NTSC Atari 2600 with a 10 KiB DPC cartridge.

[**Play in your browser**](https://imperishableneet.github.io/hangar-2600-dpc/) &middot; [Download the release](https://github.com/ImperishableNEET/hangar-2600-dpc/releases/latest) &middot; [Gameplay with sound](Hangar-DPC.mp4) &middot; [ROM](Hangar-DPC.dpc)

Open the ROM in Stella using DPC (10K). Press Fire to play or wait for the demo. Turn with Left and Right, move with Up and Down, and tap Fire to shoot. The HUD shows health on the left and kills on the right. The armor alcove to the left restores health. Clear the two encounters ahead, then turn right at the end and shoot the final enemy. Tap Fire again facing the yellow switch.

| Title | Hangar |
|---|---|
| ![Title](title.png) | ![Hangar](hangar.png) |
| Armor | Crossing |
| ![Armor](armor.png) | ![Crossing](crossing.png) |

[Guard](guard.png) &middot; [Final encounter](dark.png) &middot; [Switch](switch.png) &middot; [Results](results.png) &middot; [Game over](game-over.png)

The results show kills and remaining health. “Entering Nuclear Plant” teases the next level. Only the hangar is playable.

## Cartridge

Two 4 KiB banks hold 6507 code and data. DPC fetchers stream graphics and colors from 2 KiB of display ROM. There is no ARM or cartridge RAM. The view uses 16 strips, 64 headings and precomputed panoramas for 44 walkable cells. Position advances between cells but the perspective changes at cell boundaries. The route has three encounters with timed attacks. Slime is decorative. The last room has flickering light.

Breach Current III uses 512 four-frame steps, with the note, waveform and articulation packed into one byte per step. Gunfire interrupts percussion on the second TIA channel. The animated HUD has a separate display routine for the narrower portrait.

## Rebuild and test

Install py65 and run python build_dpc.py in this folder. The included shared/build.py provides assembler and font helpers. For capture, install Pillow and FFmpeg and set STELLA_CORE to the Stella libretro DLL. Run python capture.py . for the movie, python capture.py . --manual for the joystick replay or python capture.py . --stress for turning, death and restart.

The three Stella runs each held 262 scanlines for 2,289 complete frames. The diagnostic depends on the tested core's serialized state layout. Physical DPC cartridge operation remains unverified.

## Browser play

Select **Play with sound**, then press Space or tap Fire. Move and turn using the arrow keys, WASD or the touch pad. Pause, mute and reset are available below the game.

The browser runs the same downloadable cartridge through a local WebAssembly build of [Stella](https://github.com/stella-emu/stella/tree/6c074b814c5f02e87dcd4f77f2df0c3c023a4e60). [Emulator source, GPL license and build instructions](stella-source.zip). To run locally, serve this folder with `python -m http.server 8000 --bind 127.0.0.1` and open http://127.0.0.1:8000/.
