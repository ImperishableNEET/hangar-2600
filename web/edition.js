// Each route selects one ROM. A full navigation gives the emulator a fresh instance.
(() => {
  const editions = {
    stock: ["Stock", "Hangar-2600", "3f", 524288, "512 KiB / 3F", "title-screen", "slime-crossing"],
    dpc: ["DPC", "Hangar-DPC", "dpc", 10240, "10 KiB / DPC", "title", "crossing"],
    fx: ["FX", "Hangar-FX", "cdf", 32768, "32 KiB / CDFJ+ ARM", "title", "crossing"]
  };
  const request = new URLSearchParams(location.search).get("edition");
  const id = Object.hasOwn(editions, request) ? request : "stock";
  const [label, base, ext, size, hardware, title, poster] = editions[id];
  const el = name => document.getElementById(name);
  document.title = "Play Hangar 2600 · " + label;
  for (const link of document.querySelectorAll("nav a")) {
    if (link.textContent === label) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  el("hardware").textContent = "Doom E1M1 Demake · " + label + " · " + hardware;
  const media = "media/" + id + "/";
  const cover = el("cover").querySelector("img");
  cover.src = media + title + ".png";
  cover.alt = "Hangar 2600 " + label + " title screen";
  el("screen").dataset.size = size;
  el("rom").href = "release/" + base + "." + ext;
  el("rom").textContent = "Download " + label + " ROM";
  el("film").poster = media + poster + ".png";
  el("film").src = media + base + ".mp4";
  el("film").setAttribute("aria-label", label + " gameplay with sound");
})();
