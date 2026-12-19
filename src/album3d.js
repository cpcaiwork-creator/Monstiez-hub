// MONSTIEZ HUB: realistic 3D album shelf (three.js). Built to /album3d.js with esbuild.
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { Reflector } from "three/examples/jsm/objects/Reflector.js";

const W = 0.62, H = 2.3, D = 0.62, GAP = 0.07, ROW = 3.05, PER = 4;
const KINDS = ["mt", "sv", "neo", "gr"];
let current = null;

function cnv(w, h) { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; }
function rnd(seed) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

function noiseCanvas(w, h, base, amt, seed, blur) {
  const c = cnv(w, h), x = c.getContext("2d"), r = rnd(seed), d = x.createImageData(w, h);
  for (let i = 0; i < d.data.length; i += 4) { const v = base + (r() - 0.5) * amt; d.data[i] = d.data[i + 1] = d.data[i + 2] = v; d.data[i + 3] = 255; }
  x.putImageData(d, 0, 0);
  if (blur) { const c2 = cnv(w, h), y = c2.getContext("2d"); y.filter = `blur(${blur}px)`; y.drawImage(c, 0, 0); return c2; }
  return c;
}
function brushed(w, h, seed) {
  const c = cnv(w, h), x = c.getContext("2d"), r = rnd(seed);
  x.fillStyle = "#d2d2d2"; x.fillRect(0, 0, w, h);
  for (let i = 0; i < 900; i++) { const g = 170 + r() * 85 | 0; x.fillStyle = `rgba(${g},${g},${g},${0.1 + r() * 0.18})`; x.fillRect(r() * w, 0, 0.6 + r() * 1.4, h); }
  return c;
}
function crumple(w, h, seed) {
  const c = cnv(w, h), x = c.getContext("2d"), r = rnd(seed);
  x.fillStyle = "#808080"; x.fillRect(0, 0, w, h);
  for (let i = 0; i < 70; i++) {
    x.beginPath(); x.moveTo(r() * w, r() * h);
    for (let k = 0; k < 3; k++) x.lineTo(r() * w, r() * h);
    x.closePath(); const g = 90 + r() * 80 | 0; x.fillStyle = `rgba(${g},${g},${g},.35)`; x.fill();
  }
  const c2 = cnv(w, h), y = c2.getContext("2d"); y.filter = "blur(2px)"; y.drawImage(c, 0, 0); y.filter = "none";
  y.globalAlpha = .5; y.drawImage(noiseCanvas(w, h, 128, 60, seed + 7, 0), 0, 0); return c2;
}

function baseFill(x, kind, w, h, neo, seed) {
  if (kind === "mt") { x.fillStyle = "#161616"; x.fillRect(0, 0, w, h); x.globalAlpha = .18; x.drawImage(noiseCanvas(w, h, 128, 90, seed, 0), 0, 0); x.globalAlpha = 1; }
  if (kind === "sv") { x.drawImage(brushed(w, h, seed), 0, 0); }
  if (kind === "neo") { x.fillStyle = neo; x.fillRect(0, 0, w, h); }
  if (kind === "gr") { x.fillStyle = "#3a3a3a"; x.fillRect(0, 0, w, h); x.globalAlpha = .35; x.drawImage(crumple(w, h, seed), 0, 0); x.globalAlpha = 1; }
}

function label(kind, song, n, neo, seed) {
  const w = 256, h = Math.round(256 * H / W), c = cnv(w, h), x = c.getContext("2d");
  baseFill(x, kind, w, h, neo, seed);
  const ink = kind === "mt" ? "#ececec" : kind === "gr" ? "#c4c4c4" : "#0c0c0c";
  // number
  x.fillStyle = kind === "mt" ? neo : kind === "gr" ? "#8a8a8a" : "#0c0c0c";
  x.font = "64px Anton, Impact, sans-serif"; x.textBaseline = "top"; x.fillText(String(n).padStart(2, "0"), 22, 26);
  // vertical title
  const title = song.n.toUpperCase(), maxLen = h - 160 - 230;
  let size = 150, lines = [title];
  x.font = `${size}px Anton, "Noto Sans TC", Impact, sans-serif`;
  while (x.measureText(title).width > maxLen && size > 96) { size -= 6; x.font = `${size}px Anton, "Noto Sans TC", Impact, sans-serif`; }
  if (x.measureText(title).width > maxLen) {
    const words = title.split(" "); let best = null;
    for (let i = 1; i < words.length; i++) { const a = words.slice(0, i).join(" "), b = words.slice(i).join(" "); const m = Math.max(x.measureText(a).width, x.measureText(b).width); if (!best || m < best[0]) best = [m, a, b]; }
    size = 96; x.font = `${size}px Anton, "Noto Sans TC", Impact, sans-serif`;
    if (best) { lines = [best[1], best[2]]; while (Math.max(...lines.map(l => x.measureText(l).width)) > maxLen && size > 40) { size -= 4; x.font = `${size}px Anton, "Noto Sans TC", Impact, sans-serif`; } }
    else while (x.measureText(title).width > maxLen && size > 40) { size -= 4; x.font = `${size}px Anton, "Noto Sans TC", Impact, sans-serif`; }
  }
  x.save(); x.translate(w / 2, 160); x.rotate(Math.PI / 2); x.fillStyle = ink; x.textBaseline = "middle"; x.textAlign = "left";
  const lh = size * 0.98, off = -(lines.length - 1) * lh / 2;
  lines.forEach((l, i) => x.fillText(l, 0, off + i * lh));
  x.restore();
  if (song.mv) { x.font = "28px Anton, Impact, sans-serif"; x.textAlign = "center"; x.textBaseline = "alphabetic"; x.globalAlpha = .75; x.fillStyle = ink; x.fillText("M V", w / 2, h - 150); x.globalAlpha = 1; }
  // barcode
  const r = rnd(seed + 3); let bx = 70; x.fillStyle = ink; x.globalAlpha = .85;
  while (bx < w - 70) { const bw = 1 + (r() * 4 | 0); x.fillRect(bx, h - 120, bw, 70); bx += bw + 2 + (r() * 4 | 0); }
  x.globalAlpha = 1;
  // wear on dark boxes
  if (kind === "mt" || kind === "gr") { x.globalCompositeOperation = "multiply"; const rr = rnd(seed + 9); for (let i = 0; i < 380; i++) { x.fillStyle = kind === "mt" ? "rgba(30,30,30,.9)" : "rgba(60,60,60,.8)"; x.fillRect(rr() * w, rr() * h, 1 + rr() * 2.5, 1 + rr() * 2.5); } x.globalCompositeOperation = "source-over"; }
  return c;
}
function plain(kind, neo, seed, w = 256, h = 256) { const c = cnv(w, h); baseFill(c.getContext("2d"), kind, w, h, neo, seed); return c; }

function tex(c, renderer, srgb = true) {
  const t = new THREE.CanvasTexture(c); if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = renderer.capabilities.getMaxAnisotropy(); return t;
}

function material(kind, map, renderer, neo, seed) {
  if (kind === "mt") return new THREE.MeshStandardMaterial({ map, roughness: .62, metalness: .05, roughnessMap: tex(noiseCanvas(128, 128, 170, 70, seed, 0), renderer, false) });
  if (kind === "sv") return new THREE.MeshStandardMaterial({ map, roughness: .33, metalness: .72, envMapIntensity: 2.6, roughnessMap: tex(brushed(256, 256, seed + 1), renderer, false) });
  if (kind === "neo") return new THREE.MeshPhysicalMaterial({ map, roughness: .28, metalness: 0, clearcoat: 1, clearcoatRoughness: .06, emissive: new THREE.Color(neo), emissiveMap: map, emissiveIntensity: .12 });
  return new THREE.MeshStandardMaterial({ map, roughness: .82, metalness: .25, bumpMap: tex(crumple(256, 256, seed + 2), renderer, false), bumpScale: 2.2 });
}

export function unmount() { if (current) { current.stop(); current = null; } }

export async function mount(el, songs, opts) {
  unmount();
  const neo = opts.neo || "#7cf02b";
  try { await Promise.all([document.fonts.load("100px Anton"), document.fonts.load('100px "Noto Sans TC"')]); } catch (e) { }
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = .95;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
  const scene = new THREE.Scene(); scene.background = new THREE.Color("#0b0b0b");
  const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(new RoomEnvironment(), .04).texture; scene.environmentIntensity = .22;

  const rows = Math.ceil(songs.length / PER), boxes = [];
  // back wall with soft spotlight falloff
  const wallC = cnv(512, 512), wx = wallC.getContext("2d"), gr = wx.createRadialGradient(256, 200, 10, 256, 230, 330);
  gr.addColorStop(0, "#3a3a3a"); gr.addColorStop(.45, "#161616"); gr.addColorStop(1, "#040404"); wx.fillStyle = gr; wx.fillRect(0, 0, 512, 512);
  wx.globalAlpha = .05; wx.drawImage(noiseCanvas(512, 512, 128, 120, 5, 0), 0, 0);
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(14, 6 + rows * ROW), new THREE.MeshBasicMaterial({ map: tex(wallC, renderer) }));
  wall.position.set(0, H / 2 - (rows - 1) * ROW / 2, -1.1); wall.receiveShadow = true; scene.add(wall);

  for (let k = 0; k < rows; k++) {
    const y0 = -k * ROW, row = songs.slice(k * PER, k * PER + PER);
    // shelf slab + mirror-like top
    const slabW = 4.6;
    const slab = new THREE.Mesh(new THREE.BoxGeometry(slabW, .2, 1.5), new THREE.MeshPhysicalMaterial({ color: "#111", roughness: .25, metalness: .6, clearcoat: 1, clearcoatRoughness: .1 }));
    slab.position.set(0, y0 - .1, .1); slab.receiveShadow = true; scene.add(slab);
    const pr = Math.min(window.devicePixelRatio || 1, 2);
    const mirror = new Reflector(new THREE.PlaneGeometry(slabW, 1.5), { color: 0x3a3a3a, textureWidth: el.clientWidth * pr, textureHeight: el.clientWidth * pr * .6, clipBias: .003 });
    mirror.rotation.x = -Math.PI / 2; mirror.position.set(0, y0 + .001, .1); scene.add(mirror);
    const lip = new THREE.Mesh(new THREE.BoxGeometry(slabW, .012, .012), new THREE.MeshStandardMaterial({ color: "#ddd", metalness: 1, roughness: .2 }));
    lip.position.set(0, y0 + .002, .85); scene.add(lip);
    // dark glossy overlay so the reflection reads as polished black, not a mirror
    const gloss = new THREE.Mesh(new THREE.PlaneGeometry(slabW, 1.5), new THREE.MeshPhysicalMaterial({ color: "#000", transparent: true, opacity: .45, roughness: .2, clearcoat: 1 }));
    gloss.rotation.x = -Math.PI / 2; gloss.position.set(0, y0 + .003, .1); gloss.receiveShadow = true; scene.add(gloss);

    const total = row.length * W + (row.length - 1) * GAP + (k === rows - 1 && row.length > 1 ? .1 : 0);
    row.forEach((s, i) => {
      const n = k * PER + i, kind = KINDS[n % 4], seed = n * 97 + 13;
      const front = tex(label(kind, s, n + 1, neo, seed), renderer), side = tex(plain(kind, neo, seed + 1, 256, 512), renderer), top = tex(plain(kind, neo, seed + 2), renderer);
      const mats = [side, side, top, top, front, side].map(m => material(kind, m, renderer, neo, seed));
      const box = new THREE.Mesh(new THREE.BoxGeometry(W, H, D), mats);
      box.castShadow = box.receiveShadow = true; box.userData.url = s.url;
      const xL = -total / 2 + i * (W + GAP);
      const isLean = n === songs.length - 1 && songs.length > 1;
      const g = new THREE.Group();
      if (isLean) { g.position.set(xL + W + .1, y0, 0); box.position.set(-W / 2, H / 2, 0); g.rotation.z = -.1; }
      else { g.position.set(xL + W / 2, y0, 0); box.position.set(0, H / 2, 0); }
      g.add(box); scene.add(g); boxes.push(box);
      if (kind === "neo") { const pl = new THREE.PointLight(neo, 1.6, 2.4, 2); pl.position.set(g.position.x + (isLean ? -W / 2 : 0), y0 + .12, 1.05); scene.add(pl); }
    });
  }

  scene.add(new THREE.AmbientLight("#ffffff", .08));
  const key = new THREE.SpotLight("#ffffff", 55, 0, .5, .9, 1.6);
  key.position.set(-2.2, 5.5, 5.5); key.target.position.set(0, -(rows - 1) * ROW / 2, 0);
  key.castShadow = true; key.shadow.mapSize.set(1024, 1024); key.shadow.bias = -.0004; key.shadow.radius = 6;
  scene.add(key, key.target);
  const rim = new THREE.DirectionalLight("#cfd8ff", .9); rim.position.set(4, 3, -2); scene.add(rim);
  const fill = new THREE.DirectionalLight("#ffffff", .12); fill.position.set(3, 1, 6); scene.add(fill);

  const camera = new THREE.PerspectiveCamera(26, 1, .1, 100);
  el.innerHTML = ""; el.appendChild(renderer.domElement);
  renderer.domElement.style.cssText = "display:block;width:100%;height:100%;touch-action:pan-y";

  function fit() {
    const w = el.clientWidth, h = Math.round(w * (rows === 1 ? .9 : .75 + rows * .55));
    el.style.height = h + "px"; renderer.setSize(w, h, false); camera.aspect = w / h;
    const cy = H / 2 - (rows - 1) * ROW / 2 - .05, needH = rows * ROW + .1, needW = 3.7;
    const vf = THREE.MathUtils.degToRad(camera.fov), hf = 2 * Math.atan(Math.tan(vf / 2) * camera.aspect);
    const dist = Math.max((needH / 2) / Math.tan(vf / 2), (needW / 2) / Math.tan(hf / 2));
    camera.position.set(dist * .14, cy + dist * .3, dist); camera.lookAt(0, cy - .05, 0); camera.updateProjectionMatrix();
    render();
  }
  let raf = 0, anim = null;
  function render() { renderer.render(scene, camera); }
  function loop(t) {
    if (!anim) return; const p = Math.min(1, (t - anim.t0) / 420), lift = Math.sin(p * Math.PI) * .18;
    anim.box.position.y = anim.y + lift; render(); if (p < 1) raf = requestAnimationFrame(loop); else { anim.box.position.y = anim.y; anim = null; render(); }
  }
  const ray = new THREE.Raycaster(), v = new THREE.Vector2(); let down = null;
  function onDown(e) { down = [e.clientX, e.clientY]; }
  function onUp(e) {
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 10) return; down = null;
    const r = renderer.domElement.getBoundingClientRect(); v.set((e.clientX - r.left) / r.width * 2 - 1, -(e.clientY - r.top) / r.height * 2 + 1);
    ray.setFromCamera(v, camera); const hit = ray.intersectObjects(boxes, false)[0]; if (!hit) return;
    const b = hit.object; if (b.userData.url) window.open(b.userData.url, "_blank", "noopener");
    if (!anim) { anim = { box: b, y: b.position.y, t0: performance.now() }; raf = requestAnimationFrame(loop); }
  }
  renderer.domElement.addEventListener("pointerdown", onDown); renderer.domElement.addEventListener("pointerup", onUp);
  renderer.domElement.style.cursor = "pointer";
  const ro = new ResizeObserver(() => fit()); ro.observe(el);
  fit();
  current = {
    stop() {
      cancelAnimationFrame(raf); ro.disconnect();
      scene.traverse(o => { if (o.geometry) o.geometry.dispose(); const m = o.material; (Array.isArray(m) ? m : m ? [m] : []).forEach(mm => { for (const k in mm) if (mm[k] && mm[k].isTexture) mm[k].dispose(); mm.dispose(); }); if (o.dispose && o !== scene) try { o.dispose() } catch (e) { } });
      pm.dispose(); renderer.dispose(); renderer.forceContextLoss(); renderer.domElement.remove();
    }
  };
  return true;
}
