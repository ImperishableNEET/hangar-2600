"use strict";

const wadMusic = (() => {
  // ROM layouts for the published v1.1.0 cartridges. Check the digest before
  // writing table data, since later builds may move these tables.
  const layouts = {
    524288: ["467ffd6ec16db7a8b48719d59562b7eb164650367ddc054ba2c7367eefb1f07a",
             0x78800, 0x78d00, 0x78e40],
    10240: ["72476b787564757a3fa6914a53ef3d1a36db128fb4d8dc1c926825fb0b7bb812",
            0x1800, 0x100],
    32768: ["b04e5a28c9c336ea68dced94217bcb83bb03b5c62501d00533633fc23813bef0",
            0x733c, 0x776c]
  };

  function read(buffer) {
    const view = new DataView(buffer);
    const bytes = new Uint8Array(buffer);
    const name = (start, length) => String.fromCharCode(...bytes.subarray(start, start + length));
    if (bytes.length < 12 || !["IWAD", "PWAD"].includes(name(0, 4))) {
      throw Error("Choose a Doom WAD file.");
    }
    const count = view.getUint32(4, true);
    const directory = view.getUint32(8, true);
    if (directory > bytes.length || count > (bytes.length - directory) / 16) {
      throw Error("The WAD directory is incomplete.");
    }
    let lump;
    for (let i = 0; i < count; i++) {
      const entry = directory + i * 16;
      if (name(entry + 8, 8).replace(/\0+$/, "").toUpperCase() === "D_E1M1") {
        lump = [view.getUint32(entry, true), view.getUint32(entry + 4, true)];
      }
    }
    if (!lump) throw Error("This WAD has no D_E1M1 music.");
    const [offset, size] = lump;
    if (size < 16 || offset + size > bytes.length || name(offset, 4) !== "MUS\x1a") {
      throw Error("D_E1M1 must be a valid Doom MUS score.");
    }
    let cursor = offset + view.getUint16(offset + 6, true);
    const end = cursor + view.getUint16(offset + 4, true);
    if (cursor < offset + 16 || end > offset + size) throw Error("The MUS score is incomplete.");

    const next = () => {
      if (cursor >= end) throw Error("The MUS score ended unexpectedly.");
      return bytes[cursor++];
    };
    const attacks = new Map();
    const drums = new Uint8Array(256);
    const priority = [0, 4, 5, 2, 1, 3]; // silence, kick, snare, soft snare, hat, tom
    let tick = 0;
    while (cursor < end) {
      const event = next();
      const kind = (event >> 4) & 7;
      const channel = event & 15;
      const step = Math.round(tick * 11 / 105);
      if (kind === 6 || step >= 512) break;
      if (kind > 4) throw Error("Unsupported MUS event.");
      const value = next();
      if (kind === 4 || (kind === 1 && value & 128)) next();
      if (kind === 1) {
        const pitch = value & 127;
        if (channel === 1) attacks.set(step, Math.max(pitch, attacks.get(step) ?? 0));
        if (channel === 15) {
          let hit = 4;
          if ([35, 36].includes(pitch)) hit = 1;
          else if ([38, 40].includes(pitch)) hit = 2;
          else if ([41, 43, 45, 47, 48, 50].includes(pitch)) hit = 5;
          const i = step >> 1;
          if (priority[hit] > priority[drums[i] >> 3]) drums[i] = hit << 3;
        }
      }
      if (event & 128) {
        let delay = 0;
        let value;
        do {
          value = next();
          delay = delay * 128 + (value & 127);
          if (delay > 1000000) throw Error("Invalid MUS event delay.");
        } while (value & 128);
        tick += delay;
      }
    }
    if (!attacks.has(0)) throw Error("This arrangement requires the original D_E1M1 guitar channel.");
    const notes = new Uint16Array(512);
    for (const [step, pitch] of attacks) {
      const lead = pitch >= 60;
      const divider = ({46: 9, 47: 8, 48: 7})[pitch] ??
        (lead ? 16 : 12) * 2 ** (((lead ? 64 : 40) - pitch) / 12);
      const frequency = Math.min(31, Math.max(0, Math.round(divider) - 1));
      const tone = ((lead ? 12 : 6) << 8) | (frequency << 3);
      const chug = pitch === 40 || pitch === 45;
      notes[step] = tone | (chug ? 1 : 2);
      if (!chug && step + 1 < 512 && !attacks.has(step + 1)) notes[step + 1] = tone | 3;
    }
    if (new Set(notes).size > 32) throw Error("This score exceeds the Stock cartridge's note table.");
    return {notes, drums};
  }

  async function apply(rom, {notes, drums}) {
    const [expected, melody, rhythm, table] = layouts[rom.length];
    const digest = await crypto.subtle.digest("SHA-256", rom);
    const actual = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, "0")).join("");
    if (actual !== expected) throw Error("The WAD music option is unavailable for this ROM revision.");
    if (table !== undefined) {
      const keys = [...new Set(notes)];
      rom.set(notes.map(note => keys.indexOf(note)), melody);
      rom.fill(0, table, table + 96);
      rom.set(keys.map(note => (note >> 3) & 31), table);
      rom.set(keys.map(note => note >> 8), table + 32);
      rom.set(keys.map(note => (note & 3) << 2), table + 64);
    } else if (rom.length === 10240) {
      rom.set(notes.map(note => ((note >> 8) === 12 ? 128 : 0) | ((note & 3) << 5) | ((note >> 3) & 31)), melody);
    } else {
      const view = new DataView(rom.buffer, rom.byteOffset, rom.byteLength);
      notes.forEach((note, i) => view.setUint16(melody + 2 * i, note, true));
    }
    rom.set(drums, rhythm);
  }

  return {read, apply};
})();

