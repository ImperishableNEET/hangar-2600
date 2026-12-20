// SPDX-License-Identifier: GPL-2.0-only
"use strict";
const $ = id => document.getElementById(id);
const canvas = $("screen"), ctx = canvas.getContext("2d", {alpha:false});
const keys = {ArrowUp:16,ArrowDown:32,ArrowLeft:64,ArrowRight:128,Space:1,
              KeyW:16,KeyS:32,KeyA:64,KeyD:128};
const held = new Map();
let pulse=0;
let core, audio, rate, image, paused=false, last=0, clock=0, cursor=0;
function clear(){ pulse=0; held.clear(); paint(); }
function paint(){
  const mask=[...held.values()].reduce((a,b)=>a|b,0);
  for(const b of document.querySelectorAll("[data-key]"))
    b.classList.toggle("down", Boolean(mask & +b.dataset.key));
  return mask;
}
function pause(value){
  paused=value;
  clear();
  $("pause").textContent=paused?"Resume":"Pause";
  last=cursor=0;
  if(paused) audio.suspend(); else {$("film").pause();audio.resume();canvas.focus({preventScroll:true});}
}
function frame(now){
  if(!paused){
    clock+=last?Math.min(66,now-last):17;
    last=now;
    let redraw=false;
    while(clock>=1000/60){
      clock-=1000/60;
      const n=core._step([...held.values()].reduce((a,b)=>a|b,pulse>0?1:0));
      if(pulse) pulse--;
      redraw=true;
      if(n && !audio.muted && cursor<audio.currentTime+0.12){
        const buffer=audio.createBuffer(1,n,rate), out=buffer.getChannelData(0);
        const at=core._pcm()>>>1;
        for(let i=0;i<n;i++)out[i]=core.HEAP16[at+i]/32768;
        const src=audio.createBufferSource();
        src.buffer=buffer;src.connect(audio.destination);
        if(cursor<audio.currentTime)cursor=audio.currentTime+0.045;
        src.start(cursor);cursor+=n/rate;
      }
    }
    const wh=core._dimensions(),w=wh>>>16,h=wh&65535;
    if(redraw && w && h){
      if(canvas.width!==w || canvas.height!==h || !image){
        canvas.width=w;canvas.height=h;image=ctx.createImageData(w,h);
      }
      const start=core._picture();
      image.data.set(core.HEAPU8.subarray(start,start+w*h*4));
      ctx.putImageData(image,0,0);
    }
  }
  requestAnimationFrame(frame);
}
const wadPicker = $("wad-file");
const musicChoice = $("music-choice");
const soundtrack = $("soundtrack");
const soundtrackKey = "hangar.soundtrack.v1";
const savedScoreKey = "hangar.wadMusic.v1";

function restoreScore() {
  try {
    const score = JSON.parse(localStorage.getItem(savedScoreKey));
    if (score?.notes?.length === 512 && score?.drums?.length === 256 &&
        score.notes.every(value => Number.isInteger(value) && value >= 0 && value <= 0xcff) &&
        score.drums.every(value => Number.isInteger(value) && value >= 0 && value <= 40 && value % 8 === 0)) {
      return {notes: Uint16Array.from(score.notes), drums: Uint8Array.from(score.drums)};
    }
  } catch {
    // The picker also works when local storage is blocked.
  }
  return null;
}

let importedScore = restoreScore();
const selected = "At Doom’s Gate saved in this browser.";
function updateSoundtrack() {
  let choice;
  try {
    choice = localStorage.getItem(soundtrackKey);
  } catch {
    // The selector still works for the current page.
  }
  soundtrack.querySelector('option[value="wad"]').disabled = !importedScore;
  soundtrack.value = importedScore && choice !== "original" ? "wad" : "original";
}

soundtrack.onchange = () => {
  try {
    localStorage.setItem(soundtrackKey, soundtrack.value);
  } catch {
    // The current selection still applies when the game starts.
  }
};

updateSoundtrack();
if (importedScore) musicChoice.textContent = selected;

function rememberScore(score) {
  try {
    if (score) {
      localStorage.setItem(savedScoreKey, JSON.stringify({
        notes: Array.from(score.notes), drums: Array.from(score.drums)
      }));
    } else {
      localStorage.removeItem(savedScoreKey);
    }
    return true;
  } catch {
    return false;
  }
}

function syncSavedScore() {
  if (rate || $("start").disabled) return;
  importedScore = restoreScore();
  wadPicker.value = "";
  updateSoundtrack();
  musicChoice.textContent = importedScore ? selected : "";
}

window.addEventListener("pageshow", event => {
  if (event.persisted) syncSavedScore();
});
window.addEventListener("storage", event => {
  if (event.key === savedScoreKey || event.key === soundtrackKey || event.key === null) syncSavedScore();
});

wadPicker.onchange = async () => {
  const file = wadPicker.files[0];
  if (!file) return;
  $("start").disabled = true;
  wadPicker.disabled = $("clear-wad").disabled = true;
  try {
    importedScore = wadMusic.read(await file.arrayBuffer());
    updateSoundtrack();
    soundtrack.value = "wad";
    soundtrack.onchange();
    musicChoice.textContent = rememberScore(importedScore) ? selected :
      "At Doom’s Gate selected. Browser storage is unavailable, so select it again on your next visit.";
  } catch (error) {
    musicChoice.textContent = error.message + (importedScore ?
      " Your previous music selection is still active." : " Breach Current III will play.");
    wadPicker.value = "";
  } finally {
    $("start").disabled = false;
    wadPicker.disabled = $("clear-wad").disabled = false;
  }
};
$("clear-wad").onclick = () => {
  wadPicker.value = "";
  importedScore = null;
  const cleared = rememberScore(null);
  updateSoundtrack();
  musicChoice.textContent = cleared ? "Breach Current III selected." :
    "Breach Current III selected for this page. Browser storage is unavailable.";
};

$("start").onclick=async()=>{
  const btn=$("start");$("film").pause();$("status").textContent="";btn.disabled=true;btn.textContent="Loading cartridgeÃ¢â‚¬Â¦";
  $("music-options").hidden=true;
  try{
    audio=new AudioContext();await audio.resume();
    const response=await fetch($("rom").getAttribute("href"));
    if(!response.ok)throw Error("ROM unavailable");
    const bytes=new Uint8Array(await response.arrayBuffer());
    core=await Stella();
    if(bytes.length!==+canvas.dataset.size)throw Error("Wrong cartridge size");
    if(importedScore && soundtrack.value === "wad") await wadMusic.apply(bytes, importedScore);
    core.HEAPU8.set(bytes,core._cartridge());
    rate=core._boot(bytes.length);
    if(!rate)throw Error("Cartridge failed to boot");
    $("cover").hidden=true;canvas.hidden=false;$("tools").hidden=false;$("pad").hidden=false;
    canvas.focus({preventScroll:true});requestAnimationFrame(frame);
  }catch(e){
    console.error(typeof e==="number"?core?.getExceptionMessage(e):e);audio?.close();core=null;
    $("music-options").hidden=false;
    btn.disabled=false;btn.textContent="Retry";
    $("status").textContent=e instanceof Error ? e.message : "Could not start. Clear the WAD selection or reload this page.";
  }
};
$("pause").onclick=()=>pause(!paused);
$("mute").onclick=()=>{audio.muted=!audio.muted;$("mute").textContent=audio.muted?"Unmute":"Mute";canvas.focus({preventScroll:true});};
$("reset").onclick=()=>{core._restart();pause(false);};
window.addEventListener("keydown",e=>{
  if(!rate || paused || !keys[e.code] || e.ctrlKey || e.metaKey || e.altKey)return;
  if(e.code==="Space" && e.target.closest("button") && !e.target.dataset.key)return;
  e.preventDefault();if(e.code==="Space")pulse=3;held.set(e.code,keys[e.code]);paint();
});
window.addEventListener("keyup",e=>{held.delete(e.code);paint();});
window.addEventListener("blur",clear);
document.addEventListener("visibilitychange",()=>{if(document.hidden && rate)pause(true);});
for(const b of document.querySelectorAll("[data-key]")){
  b.oncontextmenu=e=>e.preventDefault();
  b.onpointerdown=e=>{
    e.preventDefault();if(paused)pause(false);
    b.setPointerCapture(e.pointerId);if(+b.dataset.key===1)pulse=3;held.set(e.pointerId,+b.dataset.key);paint();
  };
  b.onlostpointercapture=b.onpointercancel=b.onpointerup=e=>{held.delete(e.pointerId);paint();};
}
$("film").onplay=()=>{if(rate)pause(true);};

