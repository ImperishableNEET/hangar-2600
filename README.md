# Hangar 2600

**Hangar editions**  **Stock** &middot; [DPC (1984 hardware)](https://github.com/ImperishableNEET/hangar-2600-dpc) &middot; [FX (ARM)](https://github.com/ImperishableNEET/hangar-2600-fx)

An experimental raycaster and **Doom E1M1 demake for the stock Atari 2600**.

[**Play in your browser**](https://imperishableneet.github.io/hangar-2600/) &middot; [**Watch gameplay with sound**](https://imperishableneet.github.io/hangar-2600/#video-heading) &middot; [Download the Atari 2600 ROM](Hangar-2600.3f)

> “I'd rather play Doom on Atari!”
>
> — The Angry Video Game Nerd, [*Friday the 13th*](https://www.imdb.com/title/tt1245935/characters/nm3005544/), the line that inspired this project.

Explore the blue-carpeted hangar, climb to the green armor, cross the slime, and reach the exit switch beyond the dark room.

## Screenshots

| Title screen | Starting room |
| --- | --- |
| ![Hangar 2600 title screen with creator credit](screenshots/title-screen.png) | ![Four pillars, sunken blue carpet, and computer panels](screenshots/starting-room.png) |
| **Courtyard window** | **Slime crossing** |
| ![Pale blue sky and a low courtyard wall through the hangar window](screenshots/courtyard-window.png) | ![Zigzag walkway across the green slime](screenshots/slime-crossing.png) |

[Exit switch](screenshots/exit-switch.png) &middot; [Exit results](screenshots/results.png) &middot; [Game-over screen](screenshots/game-over.png)

## Play

Select **Play with sound** on the browser page, or open `Hangar-2600.3f` in Stella and press Fire. Up and Down move, Left and Right turn, and Fire shoots or uses a nearby switch. In the browser, Space acts as Fire.

The HUD shows health in red, shells in gold and armor in green. The portrait glances around, blinks and reacts to damage, firing and pickups. Armor restores health. Defeat the two guards and advance through the passage to collect a shotgun with six shells. It has a wider hit area than the pistol. When the shells run out, the pistol returns. After defeating the last imp, use the amber lever plate to finish. The results show time, kills, armor, and whether you found the hidden cache.

Fire starts a fresh run from Game Over. After finishing, press Fire to see the [route map](screenshots/route-map.png), then again to return to the title. “Entering Nuclear Plant” is a teaser. Only the hangar is playable. Console Reset also returns to the title.

Leave the title idle for about eight seconds to watch the 45-second attract run from spawn to the exit results. Move the stick or press Fire during the demo to return to the title.

## How it works

The **512 KiB 3F cartridge** uses bank switching with a stock 6507 and TIA. The build resolves BSP visibility and projects separate upper and lower wall edges across 32 screen strips. During play, the 6507 reads those masks from ROM. The sunken carpet, slime, and armor stairs affect the wall bases and viewing height.

There are **64 headings** and 11,520 views. Pillar side faces use alternating scanlines for shading. Projected lintels frame the passages, and six depth samples trace the walkway across the slime. The TIA plays the 34-second *Breach Current III* loop. Weapon sounds, pickups, hits and enemy cues temporarily take priority over the music. The attract run feeds recorded joystick and Fire inputs through the game code.

Stella verified **262 scanlines per complete NTSC frame** on the title screen, through the walkthrough, and across all 11,520 views. The screenshots and video were captured in Stella. Physical hardware remains untested.

<details>
<summary>ROM layout and capture comparisons</summary>

The views use 472,320 bytes of ROM, including 414,720 bytes of wall masks. Each 41-byte view stores three upper bands, six masks for the lower bands and shading, and five bytes of floor and object data. At the slime crossing, the six masks hold floor samples instead. Banks 1–240 each hold 48 views. Shared graphics live in their own bank. The cartridge uses no coprocessor or extra RAM.

[Earlier screenshots](screenshots/before) &middot; [Earlier wall-depth comparison, close](screenshots/close-wall.png) and [far](screenshots/far-wall.png)

</details>

## Build

Install `py65` with `python -m pip install py65`, then run `python build.py`.

To reproduce the gameplay capture, install Pillow and FFmpeg and set `STELLA_CORE` to the Stella libretro DLL. Run `python capture.py .` to record the attract run, `python capture.py . manual` to replay the joystick inputs or `python capture.py . stress` to exercise all 11,520 views. The scanline check uses the tested Stella core's save-state layout.

## Credits

- Doom and E1M1: Hangar — id Software
- Music &mdash; *Breach Current III*, an original two-voice TIA composition.

## Browser play

Select **Play with sound**, then press Space or tap Fire. Move and turn using the arrow keys, WASD or the touch pad. Pause, mute and reset are available below the game.

The browser runs the same downloadable cartridge through a local WebAssembly build of [Stella](https://github.com/stella-emu/stella/tree/6c074b814c5f02e87dcd4f77f2df0c3c023a4e60). [Emulator source, GPL license and build instructions](stella-source.zip). To run locally, serve this folder with `python -m http.server 8000 --bind 127.0.0.1` and open http://127.0.0.1:8000/.
