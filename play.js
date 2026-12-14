const launch = document.querySelector("#start");
const cartridge = document.querySelector("#cartridge");
const screen = document.querySelector("#javatari-screen");
const status = document.querySelector("#status");

if (window.Javatari) {
  Object.assign(window.Javatari, {
    AUTO_START: false,
    AUTO_POWER_ON_DELAY: 0,
    ALLOW_URL_PARAMETERS: false,
    CARTRIDGE_URL: "./Hangar-2600.3f",
    CARTRIDGE_FORMAT: "3F",
    CARTRIDGE_CHANGE_DISABLED: true,
    SCREEN_FULLSCREEN_MODE: 0,
    SCREEN_CRT_MODE: 0,
    SCREEN_FILTER_MODE: 0,
  });
}

launch.addEventListener("click", () => {
  if (typeof window.Javatari?.start !== "function") {
    status.textContent = "The browser emulator could not load. The ROM and gameplay video are available below.";
    return;
  }

  cartridge.hidden = true;
  screen.hidden = false;
  try {
    window.Javatari.start(true);
    window.Javatari.room.screen.focus();
  } catch (error) {
    status.textContent = "The emulator could not start. The ROM and gameplay video are available below.";
    console.error(error);
  }
});
