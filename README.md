# Hangar 2600 DPC

**Hangar editions**  [Stock](https://github.com/ImperishableNEET/hangar-2600) &middot; **DPC (1984 hardware)** &middot; [FX (ARM)](https://github.com/ImperishableNEET/hangar-2600-fx)

An experimental Doom E1M1 demake for an unmodified NTSC Atari 2600 with a 10 KiB DPC cartridge.

[Download the release](https://github.com/ImperishableNEET/hangar-2600-dpc/releases/latest) &middot; [Gameplay with sound](Hangar-DPC.mp4) &middot; [ROM](Hangar-DPC.dpc)

Open the ROM in Stella using DPC (10K). Press Fire to play or wait for the demo. Turn with Left and Right, move with Up and Down, and tap Fire to shoot. The HUD shows health on the left and kills on the right. The armor alcove to the left restores health. Clear the two encounters ahead, then turn right at the end and shoot the final enemy. Tap Fire again facing the yellow switch.

| Title | Hangar |
|---|---|
| ![Title](title.png) | ![Hangar](hangar.png) |
| Armor | Crossing |
| ![Armor](armor.png) | ![Crossing](crossing.png) |

[Guard](guard.png) &middot; [Final encounter](dark.png) &middot; [Switch](switch.png) &middot; [Results](results.png) &middot; [Game over](game-over.png)

## Cartridge

Two 4 KiB banks hold 6507 code and data. DPC fetchers stream graphics and colors from 2 KiB of display ROM. There is no ARM or cartridge RAM. The view uses 16 strips, 64 headings and precomputed panoramas for 44 walkable cells. Position advances between cells but the perspective changes at cell boundaries. The route has three encounters with timed attacks. Slime is decorative. The last room has flickering light.

Breach Current III uses 512 four-frame steps, with the note, waveform and articulation packed into one byte per step. Gunfire interrupts percussion on the second TIA channel. The animated HUD has a separate display routine for the narrower portrait.

## Rebuild and test

Install py65 and run python build_dpc.py in this folder. The included shared/build.py provides assembler and font helpers. For capture, install Pillow and FFmpeg and set STELLA_CORE to the Stella libretro DLL. Run python capture.py . for the movie, python capture.py . --manual for the joystick replay or python capture.py . --stress for turning, death and restart.

The three Stella runs each held 262 scanlines for 2,289 complete frames. The diagnostic depends on the tested core's serialized state layout. Physical DPC cartridge operation remains unverified.
