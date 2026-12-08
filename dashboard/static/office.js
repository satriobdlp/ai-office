/* Kantor Virtual HQ — Three.js (r159). Semua gerakan dihitung di browser: 0 token.
   Data: SSE /office/stream (status & log agen, sudah disaring server) + polling /office/api/state (angka, tugas, jadwal).
   Semua teks dari server dipasang lewat textContent, tidak pernah innerHTML. */
(() => {
'use strict';
const CFG = window.OFFICE_CFG || {};
const $ = id => document.getElementById(id);
const OWNER = CFG.mode === 'owner';
const DIVS = CFG.divs || {};
const el = (tag, cls, txt) => { const d = document.createElement(tag); if (cls) d.className = cls; if (txt != null) d.textContent = txt; return d; };

/* ============================== util ============================== */
const fmtNum = n => { n = +n || 0; if (n >= 1e9) return (n / 1e9).toFixed(1).replace('.0', '') + 'M'; if (n >= 1e6) return Math.round(n / 1e6) + 'jt';
  if (n >= 1e3) return (n >= 1e5 ? Math.round(n / 1e3) : (n / 1e3).toFixed(1).replace('.0', '')) + 'rb'; return String(n); };
const ago = ts => { const s = Math.max(0, Date.now() / 1000 - ts); if (s < 60) return 'baru'; if (s < 3600) return Math.floor(s / 60) + 'm';
  if (s < 86400) return Math.floor(s / 3600) + 'j'; return Math.floor(s / 86400) + 'h'; };
const wib = (ts, sec) => new Date(ts * 1000).toLocaleTimeString('id-ID', { timeZone: CFG.tz || 'Asia/Jakarta', hour: '2-digit', minute: '2-digit', ...(sec ? { second: '2-digit' } : {}) }).replace(/:/g, '.');
const hourWIB = () => +new Date().toLocaleString('en-GB', { timeZone: CFG.tz || 'Asia/Jakarta', hour: '2-digit', hour12: false });
function hash(s) { let h = 2166136261; for (const c of String(s)) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
function rng(seed) { let s = seed || 1; return () => (s = Math.imul(s ^ (s >>> 15), 2246822507) ^ Math.imul(s ^ (s >>> 13), 3266489909), ((s ^= s >>> 16) >>> 0) / 4294967296); }
const lerp = (a, b, t) => a + (b - a) * t;
const short = a => a ? (a.alias || a.title.split(' — ')[0]) : '';
const roleLabel = a => (a.title.split(' — ')[1] || '').trim();

/* ============================== state ============================== */
let agents = [], byName = {}, feed = [], meeting = { active: false }, apiState = null, selected = null, hovered = null, filter = 'all', followAgent = null;
const ACT_TEXT = { code: 'ngoding', terminal: 'jalanin perintah', browse: 'browsing', sheet: 'cek data', ads: 'cek iklan', doc: 'nulis dokumen',
  review: 'review hasil', plan: 'atur tugas', notes: 'baca Obsidian', sop: 'baca SOP', talk: 'ngobrol', phone: 'kirim pesan', think: 'mikir',
  wait: 'nunggu owner', error: 'error!', work: 'kerja', idle: 'siaga' };
const IDLE_TEXT = { desk: 'siaga', coffee: 'ngopi', stool: 'ngopi di bar', cat: 'main sama Mochi', sofa: 'santai di sofa', beanbag: 'makan pizza di bean bag',
  window: 'lihat pemandangan', board: 'cek papan tugas' };

/* ============================== three setup ============================== */
const stage = $('stage'), canvas = $('gl'), ov = $('ov');
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, powerPreference: 'high-performance' });
} catch (e) { $('nogl').hidden = false; canvas.style.display = 'none'; }
if (!renderer) { const n = $('nogl'); if (n) n.hidden = false; return; }
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(30, 1, 0.5, 400);
const W = 28, D = 26.8, WALL_H = 3.3;

const hemi = new THREE.HemisphereLight(0xffffff, 0xcdb89a, 1.6); scene.add(hemi);
const amb = new THREE.AmbientLight(0xffffff, 0.35); scene.add(amb);
const sun = new THREE.DirectionalLight(0xfff3e0, 2.2);
sun.position.set(W / 2 + 14, 26, D / 2 + 9); sun.target.position.set(W / 2, 0, D / 2);
sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -24, right: 24, top: 24, bottom: -24, near: 1, far: 80 }); sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.02;
scene.add(sun, sun.target);
const nightLights = [];
[[4, 4], [9, 4], [14, 4], [4, 10.5], [9.5, 10.5], [15, 10], [4.5, 17.3], [22, 2.5], [23.3, 12], [7, 23.5], [21, 23.5]].forEach(([x, z]) => {
  const p = new THREE.PointLight(0xffc27a, 0, 9, 1.6); p.position.set(x, 2.6, z); scene.add(p); nightLights.push(p); });

/* ---------- materials ---------- */
const MC = {};
function mat(color, o = {}) { const k = color + JSON.stringify(o); if (!MC[k]) { const { flat, ...rest } = o; MC[k] = new THREE.MeshStandardMaterial({ color, roughness: .82, metalness: 0, flatShading: !!flat, ...rest }); } return MC[k]; }
const GC = {};
const G = (k, f) => GC[k] || (GC[k] = f());
const boxG = (w, h, d) => G(`b${w},${h},${d}`, () => new THREE.BoxGeometry(w, h, d));
const cylG = (rt, rb, h, s = 12) => G(`c${rt},${rb},${h},${s}`, () => new THREE.CylinderGeometry(rt, rb, h, s));
const sphG = (r, w = 14, h = 10) => G(`s${r},${w},${h}`, () => new THREE.SphereGeometry(r, w, h));
const capG = (r, l, s = 8) => G(`p${r},${l},${s}`, () => new THREE.CapsuleGeometry(r, l, 4, s));
function mesh(g, m, x = 0, y = 0, z = 0, parent, cast = true, recv = true) { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = cast; o.receiveShadow = recv; if (parent) parent.add(o); return o; }
const box = (w, h, d, m, x, y, z, p, cast, recv) => mesh(boxG(w, h, d), m, x, y, z, p, cast, recv);

/* ---------- canvas textures ---------- */
function canvasTex(w, h, draw, repeat) { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); draw(g, w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); } t.userData = { c, g }; return t; }
const woodTex = canvasTex(512, 512, (g, w, h) => {
  const r = rng(7); const base = ['#e9d5b3', '#e3cca6', '#eedbbb', '#e6d0ab', '#ddc49c'];
  const ph = 64; for (let y = 0; y < h; y += ph) { let x = -Math.floor(r() * 200);
    while (x < w) { const L = 120 + r() * 160; g.fillStyle = base[Math.floor(r() * base.length)]; g.fillRect(x, y, L, ph);
      g.strokeStyle = 'rgba(120,90,50,.10)'; for (let i = 0; i < 6; i++) { g.beginPath(); const yy = y + 6 + r() * (ph - 12); g.moveTo(x, yy); g.bezierCurveTo(x + L * .3, yy + 3, x + L * .6, yy - 3, x + L, yy); g.stroke(); }
      g.fillStyle = 'rgba(110,80,45,.28)'; g.fillRect(x, y, 2, ph); x += L; }
    g.fillStyle = 'rgba(110,80,45,.25)'; g.fillRect(0, y, w, 2); } }, [W / 4, D / 4]);
function rugTex(col) { return canvasTex(256, 256, (g, w, h) => { g.fillStyle = col; g.fillRect(0, 0, w, h);
  g.strokeStyle = 'rgba(255,255,255,.55)'; g.lineWidth = 7; g.strokeRect(16, 16, w - 32, h - 32); g.strokeStyle = 'rgba(0,0,0,.06)'; g.lineWidth = 3; g.strokeRect(30, 30, w - 60, h - 60); }); }
const mixHex = (a, b, t) => { const A = new THREE.Color(a), B = new THREE.Color(b); return '#' + A.lerp(B, t).getHexString(); };
function cityDraw(g, w, h, night) {
  const gr = g.createLinearGradient(0, 0, 0, h); if (night) { gr.addColorStop(0, '#0d1633'); gr.addColorStop(1, '#22305e'); } else { gr.addColorStop(0, '#8fc3ec'); gr.addColorStop(1, '#d8ecfa'); }
  g.fillStyle = gr; g.fillRect(0, 0, w, h); const r = rng(night ? 11 : 11);
  if (!night) { g.fillStyle = 'rgba(255,255,255,.75)'; for (let i = 0; i < 4; i++) { const x = r() * w, y = 20 + r() * 50; g.beginPath(); g.ellipse(x, y, 40 + r() * 30, 9, 0, 0, 7); g.fill(); } }
  for (let layer = 0; layer < 2; layer++) { let x = -10; while (x < w) { const bw = 26 + r() * 40, bh = (layer ? 60 : 110) + r() * (layer ? 70 : 90);
    g.fillStyle = night ? (layer ? '#1a2346' : '#141b37') : (layer ? '#9db6cc' : '#7f9bb5'); g.fillRect(x, h - bh, bw, bh);
    for (let yy = h - bh + 6; yy < h - 4; yy += 9) for (let xx = x + 4; xx < x + bw - 4; xx += 7) { const lit = r();
      g.fillStyle = night ? (lit > .55 ? `rgba(255,${200 + Math.floor(r() * 40)},120,${.6 + r() * .4})` : 'rgba(40,55,95,.8)') : (lit > .5 ? 'rgba(220,235,248,.9)' : 'rgba(120,145,170,.6)'); g.fillRect(xx, yy, 3.5, 5); }
    x += bw + 2 + r() * 8; } }
}
const cityDay = canvasTex(256, 192, (g, w, h) => cityDraw(g, w, h, false));
const cityNight = canvasTex(256, 192, (g, w, h) => cityDraw(g, w, h, true));
const windowMat = new THREE.MeshBasicMaterial({ map: cityDay });

/* ---------- palette ---------- */
const P = { wallIn: '#ece8e1', wallTop: '#d8d2c8', wood: '#5a3b2b', woodLight: '#c9a77d', frame: '#f4f2ee', dark: '#262a30', chair: '#2a2d33', metal: '#9aa1a8',
  sofa: '#d6cdbf', cream: '#efe4c9', pot: '#d9c7a8', leaf: '#3f8f6b', leaf2: '#5aa57d', screen: '#16191d' };

/* ============================== static scene ============================== */
const staticRoot = new THREE.Group(); scene.add(staticRoot);
const dyn = new THREE.Group(); scene.add(dyn);
const floor = mesh(new THREE.PlaneGeometry(W, D), new THREE.MeshStandardMaterial({ map: woodTex, roughness: .9 }), W / 2, 0, D / 2, scene, false, true);
floor.rotation.x = -Math.PI / 2;
const base = box(W + .4, .35, D + .4, mat('#cbb89a'), W / 2, -.18, D / 2, scene, false, false);

/* walls: 4 sisi, sisi yang menghadap kamera disembunyikan agar ruangan terlihat dari mana saja */
const walls = [];
function wall(axis, pos, from, to, inward, windows) {
  const g = new THREE.Group(); const len = to - from, t = .22;
  const m = mat(P.wallIn); const w = axis === 'x' ? box(len, WALL_H, t, m, from + len / 2, WALL_H / 2, pos, g) : box(t, WALL_H, len, m, pos, WALL_H / 2, from + len / 2, g);
  box(axis === 'x' ? len : t + .02, .08, axis === 'x' ? t + .02 : len, mat(P.wallTop), axis === 'x' ? from + len / 2 : pos, WALL_H + .04, axis === 'x' ? pos : from + len / 2, g);
  box(axis === 'x' ? len : .04, .12, axis === 'x' ? .04 : len, mat('#d9d3c8'), axis === 'x' ? from + len / 2 : pos + inward * .13, .06, axis === 'x' ? pos + inward * .13 : from + len / 2, g, false);
  (windows || []).forEach(([a, b, y0, y1]) => {
    const wl = b - a, wh = y1 - y0, c = (a + b) / 2, yc = (y0 + y1) / 2, off = inward * .12;
    const pane = new THREE.Mesh(new THREE.PlaneGeometry(wl, wh), windowMat); pane.userData.window = true;
    if (axis === 'x') { pane.position.set(c, yc, pos + off); if (inward < 0) pane.rotation.y = Math.PI; } else { pane.position.set(pos + off, yc, c); pane.rotation.y = inward > 0 ? Math.PI / 2 : -Math.PI / 2; }
    g.add(pane);
    const fm = mat(P.frame), fo = off + inward * .02;
    const bar = (L, horiz, u, y) => axis === 'x' ? box(horiz ? L : .07, horiz ? .07 : L, .06, fm, u, y, pos + fo, g, false) : box(.06, horiz ? .07 : L, horiz ? L : .07, fm, pos + fo, y, u, g, false);
    bar(wl + .1, true, c, y0); bar(wl + .1, true, c, y1); bar(wh, false, a, yc); bar(wh, false, b, yc);
    const n = Math.max(1, Math.round(wl / 1.25)); for (let i = 1; i < n; i++) bar(wh, false, a + wl * i / n, yc);
    bar(wl, true, c, y0 + wh * .62);
    box(axis === 'x' ? wl + .3 : .2, .06, axis === 'x' ? .2 : wl + .3, mat('#e7e2d8'), axis === 'x' ? c : pos + inward * .2, y0 - .03, axis === 'x' ? pos + inward * .2 : c, g);
  });
  g.userData = { axis, pos, inward }; dyn.add(g); walls.push(g); return g;
}
wall('x', 0, 0, W, 1, [[.8, 5.4, 1.15, 2.85], [6.2, 10.8, 1.15, 2.85], [19.6, 23.6, 1.35, 2.9], [24, 27.4, 1.35, 2.9]]);
wall('z', 0, 0, D, 1, [[1, 5, 1.15, 2.85], [9.5, 13.5, 1.15, 2.85], [15, 19, 1.15, 2.85], [21.5, 25.5, 1.15, 2.85]]);
wall('x', D, 0, W, -1, [[3, 8, 1.15, 2.85], [11, 17, 1.15, 2.85], [20, 26, 1.15, 2.85]]);
wall('z', W, 0, D, -1, [[2, 6, 1.15, 2.85], [9, 13, 1.15, 2.85], [15, 19, 1.15, 2.85], [21.5, 25.5, 1.15, 2.85]]);

/* ---------- obstacles (navigasi) ---------- */
const OBST = [];
const block = (x0, z0, x1, z1) => OBST.push([Math.min(x0, x1), Math.min(z0, z1), Math.max(x0, x1), Math.max(z0, z1)]);

/* ---------- furniture builders ---------- */
function plant(x, z, s = 1, parent = staticRoot) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.scale.setScalar(s);
  mesh(cylG(.2, .16, .42, 6), mat(P.pot, { flat: true }), 0, .21, 0, g); mesh(cylG(.17, .17, .03, 6), mat('#5b4636'), 0, .41, 0, g);
  const r = rng(hash(x * 31 + z)); for (let i = 0; i < 9; i++) { const l = mesh(G('leaf', () => new THREE.ConeGeometry(.05, .9, 4)), mat(i % 2 ? P.leaf : P.leaf2, { flat: true }), 0, .78, 0, g);
    l.rotation.set((r() - .5) * .9, r() * 6.28, (r() - .5) * .9); l.scale.y = .7 + r() * .6; }
  parent.add(g); block(x - .25 * s, z - .25 * s, x + .25 * s, z + .25 * s); return g;
}
const lampShades = [];
function deskLamp(x, y, z, parent) {
  mesh(cylG(.09, .1, .03, 10), mat('#e8e6e1'), x, y + .015, z, parent);
  mesh(cylG(.012, .012, .42, 6), mat(P.metal), x, y + .22, z, parent);
  const sh = mesh(cylG(.1, .16, .2, 6, 1), mat(P.cream, { flat: true, emissive: '#ffd59a', emissiveIntensity: 0 }), x, y + .48, z, parent); lampShades.push(sh.material); return sh;
}
function floorLamp(x, z) { mesh(cylG(.18, .2, .03, 12), mat('#e8e6e1'), x, .015, z, staticRoot); mesh(cylG(.02, .02, 1.5, 6), mat(P.metal), x, .76, z, staticRoot);
  mesh(cylG(.2, .3, .38, 6), mat(P.cream, { flat: true, emissive: '#ffd59a', emissiveIntensity: 0 }), x, 1.6, z, staticRoot); block(x - .2, z - .2, x + .2, z + .2); }
function officeChair(x, z, yaw, parent = staticRoot) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = yaw; const m = mat(P.chair);
  for (let i = 0; i < 5; i++) { const s = box(.05, .04, .3, m, 0, .06, 0, g, false); s.rotation.y = i * Math.PI * 2 / 5; s.translateZ(.15); }
  mesh(cylG(.03, .03, .34, 6), mat('#444a52'), 0, .25, 0, g, false);
  box(.5, .09, .48, m, 0, .45, .02, g);
  box(.48, .6, .08, m, 0, .82, -.25, g).rotation.x = -.08;
  box(.06, .05, .3, m, -.27, .66, 0, g); box(.06, .05, .3, m, .27, .66, 0, g); box(.04, .2, .04, m, -.27, .55, .05, g, false); box(.04, .2, .04, m, .27, .55, .05, g, false);
  parent.add(g); return g;
}
/* screens: canvas per meja, digambar ulang hanya saat aktivitas berubah */
function makeScreen() { const t = canvasTex(192, 120, (g, w, h) => { g.fillStyle = '#15181c'; g.fillRect(0, 0, w, h); });
  return { tex: t, mat: new THREE.MeshBasicMaterial({ map: t, toneMapped: false }), act: '', phase: 0 }; }
function drawScreen(s, act, tick) {
  const { g } = s.tex.userData, w = 192, h = 120, r = rng(hash(act) + (tick || 0) * 7919);
  const lines = (bg, cols, step, x0 = 8, scroll = 0) => { g.fillStyle = bg; g.fillRect(0, 0, w, h); for (let y = 8 - scroll % step; y < h - 4; y += step) { let x = x0 + Math.floor(r() * 3) * 8;
    const n = 1 + Math.floor(r() * 3); for (let k = 0; k < n; k++) { const L = 12 + r() * 46; g.fillStyle = cols[Math.floor(r() * cols.length)]; g.fillRect(x, y, L, 4); x += L + 6; } } };
  const bar = (c) => { g.fillStyle = c; g.fillRect(0, 0, w, 12); };
  switch (act) {
    case 'code': case 'think': lines('#1e2329', ['#7fd1b9', '#e5c07b', '#61afef', '#c678dd', '#abb2bf', '#e06c75'], 9, 10, (tick || 0) * 3); g.fillStyle = '#2b313a'; g.fillRect(0, 0, 7, h); break;
    case 'terminal': lines('#0d1117', ['#3fb950', '#8b949e', '#3fb950'], 9, 6, (tick || 0) * 4); break;
    case 'ads': { g.fillStyle = '#f6f8fb'; g.fillRect(0, 0, w, h); bar('#1877f2'); for (let i = 0; i < 3; i++) { g.fillStyle = '#fff'; g.fillRect(8 + i * 61, 18, 55, 24); g.fillStyle = ['#1877f2', '#2fb26b', '#e8604c'][i]; g.fillRect(12 + i * 61, 32, 20 + r() * 25, 5); }
      g.fillStyle = '#fff'; g.fillRect(8, 48, 176, 64); g.strokeStyle = '#1877f2'; g.lineWidth = 2; g.beginPath(); for (let i = 0; i <= 10; i++) { const y = 100 - r() * 40 - i * 2; i ? g.lineTo(14 + i * 16, y) : g.moveTo(14, y); } g.stroke();
      for (let i = 0; i < 8; i++) { g.fillStyle = 'rgba(47,178,107,.55)'; const bh = 6 + r() * 22; g.fillRect(16 + i * 21, 110 - bh, 10, bh); } break; }
    case 'sheet': { g.fillStyle = '#fff'; g.fillRect(0, 0, w, h); bar('#1e8e3e'); g.strokeStyle = '#dadce0'; for (let x = 0; x < w; x += 30) { g.beginPath(); g.moveTo(x, 12); g.lineTo(x, h); g.stroke(); }
      for (let y = 12; y < h; y += 10) { g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); } g.fillStyle = '#5f6368'; for (let y = 15; y < h; y += 10) for (let x = 4; x < w; x += 30) if (r() > .3) g.fillRect(x, y, 8 + r() * 16, 4); break; }
    case 'browse': { g.fillStyle = '#fff'; g.fillRect(0, 0, w, h); g.fillStyle = '#e8eaed'; g.fillRect(0, 0, w, 14); g.fillStyle = '#fff'; g.fillRect(30, 3, 130, 8);
      g.fillStyle = '#4a6cf7'; g.fillRect(10, 22, 90, 10); g.fillStyle = '#c9ced6'; for (let y = 40; y < 70; y += 8) g.fillRect(10, y, 100 + r() * 60, 4); g.fillStyle = '#e9edf5'; g.fillRect(10, 76, 80, 36); g.fillRect(100, 76, 80, 36); break; }
    case 'doc': case 'review': case 'sop': { g.fillStyle = '#eef0f3'; g.fillRect(0, 0, w, h); g.fillStyle = '#fff'; g.fillRect(28, 6, 136, 114); g.fillStyle = act === 'review' ? '#e07a00' : '#3b5bdb'; g.fillRect(38, 14, 70, 7);
      g.fillStyle = '#9aa3ad'; for (let y = 28; y < 116; y += 8) { if (act === 'sop') { g.strokeStyle = '#2fb26b'; g.strokeRect(38, y - 1, 5, 5); } g.fillRect(act === 'sop' ? 48 : 38, y, 60 + r() * 50, 3.5); } break; }
    case 'notes': { g.fillStyle = '#1e1e24'; g.fillRect(0, 0, w, h); g.fillStyle = '#26262e'; g.fillRect(0, 0, 44, h); g.fillStyle = '#7c6cf2'; for (let y = 8; y < h; y += 10) g.fillRect(6, y, 24 + r() * 10, 3);
      g.fillStyle = '#dcddde'; g.fillRect(54, 10, 70, 7); for (let y = 26; y < h - 4; y += 9) { g.fillStyle = r() > .75 ? '#a395ff' : '#9a9aa5'; g.fillRect(54, y, 40 + r() * 90, 3.5); } break; }
    case 'plan': { g.fillStyle = '#f3f4f6'; g.fillRect(0, 0, w, h); bar('#334155'); ['#fde68a', '#bfdbfe', '#bbf7d0'].forEach((c, i) => { g.fillStyle = '#e5e7eb'; g.fillRect(6 + i * 62, 16, 56, 100);
      for (let k = 0; k < 2 + Math.floor(r() * 3); k++) { g.fillStyle = c; g.fillRect(10 + i * 62, 22 + k * 20, 48, 15); } }); break; }
    case 'talk': case 'phone': case 'wait': { g.fillStyle = '#f0f2f5'; g.fillRect(0, 0, w, h); bar('#0088cc'); for (let i = 0; i < 5; i++) { const me = i % 2; g.fillStyle = me ? '#d9fdd3' : '#fff'; const bw = 50 + r() * 60; g.fillRect(me ? w - bw - 10 : 10, 20 + i * 19, bw, 13); } break; }
    case 'error': { g.fillStyle = '#5b1111'; g.fillRect(0, 0, w, h); g.fillStyle = '#ff6b6b'; g.font = 'bold 54px system-ui'; g.textAlign = 'center'; g.fillText('!', w / 2, 82); break; }
    default: { const gr = g.createLinearGradient(0, 0, w, h); gr.addColorStop(0, '#1b2433'); gr.addColorStop(1, '#2c3e57'); g.fillStyle = gr; g.fillRect(0, 0, w, h);
      g.fillStyle = 'rgba(255,255,255,.18)'; g.font = '600 15px system-ui'; g.textAlign = 'center'; g.fillText('N.A.T.A.', w / 2, h / 2 + 5); }
  }
  s.tex.needsUpdate = true; s.act = act;
}
function desk(x, z, opt = {}) {
  const g = new THREE.Group(); g.position.set(x, 0, z); const wm = mat(P.wood), w = opt.w || 1.5, d = .76;
  box(w, .06, d, wm, 0, .74, 0, g);
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([a, b]) => box(.06, .72, .06, wm, a * (w / 2 - .05), .36, b * (d / 2 - .05), g));
  box(.42, .5, d - .1, mat('#4c3123'), w / 2 - .26, .47, 0, g); box(.3, .03, .02, mat('#b08d5a'), w / 2 - .26, .55, d / 2 - .04, g, false);
  // monitor menghadap kursi (+z)
  box(.16, .02, .12, mat('#2e3238'), 0, .78, -.2, g); box(.04, .22, .03, mat('#2e3238'), 0, .89, -.23, g);
  box(.66, .42, .04, mat('#1f2328'), 0, 1.12, -.2, g);
  const sc = makeScreen(); const sp = new THREE.Mesh(new THREE.PlaneGeometry(.6, .37), sc.mat); sp.position.set(0, 1.12, -.177); sp.userData.dynamic = true; g.add(sp);
  box(.46, .025, .15, mat('#2b2f35'), 0, .785, .12, g, false); box(.07, .025, .1, mat('#2b2f35'), .34, .785, .12, g, false);
  const r = rng(hash(x * 13 + z * 7)); mesh(cylG(.045, .04, .1, 10), mat(['#2e7d5b', '#3c6fd1', '#c0392b', '#7b4bb3', '#d1a33c'][Math.floor(r() * 5)]), .48 * (r() > .5 ? 1 : -1) * .7, .82, .15, g, false);
  mesh(cylG(.06, .05, .09, 6), mat(P.pot, { flat: true }), -w / 2 + .22, .82, .2, g, false); mesh(G('cact', () => new THREE.ConeGeometry(.05, .16, 5)), mat(P.leaf, { flat: true }), -w / 2 + .22, .94, .2, g, false);
  deskLamp(-w / 2 + .2, .77, -.22, g);
  if (opt.papers) for (let i = 0; i < 3; i++) box(.22, .02, .3, mat(['#fff', '#f6e7a6', '#dfe9f7'][i]), w / 2 - .5 + i * .05, .78 + i * .02, .05, g, false);
  staticRoot.add(g); block(x - w / 2, z - d / 2, x + w / 2, z + d / 2);
  return { screen: sc, x, z };
}
function cubicleDivider(x, z, col = '#888') {
  const g = new THREE.Group(); g.position.set(x, 0, z);
  const len = .94, th = .05, totalH = 1.28, bottomY = .08;
  const panelH = totalH - bottomY, centerY = bottomY + panelH / 2;
  const fm = mat('#9aa1a8'), cMat = mat(mixHex('#657385', col, .28), { roughness: .92 }), topMat = mat(mixHex(col, '#ffffff', .2));
  // kaki penyangga metal ke lantai
  box(.08, .015, .16, fm, 0, .008, -.3, g, false); box(.08, .015, .16, fm, 0, .008, .3, g, false);
  box(.03, bottomY, .035, fm, 0, bottomY / 2, -.3, g, false); box(.03, bottomY, .035, fm, 0, bottomY / 2, .3, g, false);
  // rangka aluminium
  box(th, .03, len, fm, 0, bottomY + .015, 0, g); box(th, .03, len, fm, 0, totalH - .015, 0, g);
  box(th, panelH, .03, fm, 0, centerY, -len / 2 + .015, g); box(th, panelH, .03, fm, 0, centerY, len / 2 - .015, g);
  // panel akustik fabric
  box(th - .012, panelH - .05, len - .05, cMat, 0, centerY, 0, g);
  // trim aksen warna divisi di bagian atas
  box(th + .006, .02, len + .006, topMat, 0, totalH + .01, 0, g);
  // sticky note / memo tempel di kedua sisi cubicle
  const r = rng(hash(x * 37 + z * 19));
  const noteCols = ['#fef08a', '#bbf7d0', '#fed7aa', '#bfdbfe'];
  box(.004, .1, .1, mat(noteCols[Math.floor(r() * 4)]), th / 2 + .002, centerY + .08, (r() - .5) * .28, g, false);
  box(.004, .09, .09, mat(noteCols[Math.floor(r() * 4)]), -th / 2 - .002, centerY + .04, (r() - .5) * .28, g, false);
  staticRoot.add(g); block(x - .05, z - len / 2, x + .05, z + len / 2);
  return g;
}
function sofa(x, z, yaw, len = 3.2) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = yaw; const m = mat(P.sofa, { flat: true }), c = mat('#ddd5c8', { flat: true });
  box(len, .38, .9, m, 0, .25, 0, g); box(len, .7, .22, m, 0, .62, -.38, g); box(.22, .58, .9, m, -len / 2 + .11, .42, 0, g); box(.22, .58, .9, m, len / 2 - .11, .42, 0, g);
  const n = Math.round((len - .44) / .95); for (let i = 0; i < n; i++) box((len - .5) / n - .04, .12, .62, c, -len / 2 + .25 + (i + .5) * (len - .5) / n, .5, .08, g);
  staticRoot.add(g); return g;
}
function armchair(x, z, yaw) { const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = yaw; const m = mat(P.sofa, { flat: true });
  box(1, .38, .9, m, 0, .25, 0, g); box(1, .7, .2, m, 0, .62, -.38, g); box(.2, .55, .9, m, -.42, .42, 0, g); box(.2, .55, .9, m, .42, .42, 0, g); box(.62, .12, .62, mat('#ddd5c8'), 0, .5, .06, g); staticRoot.add(g); }
function beanBag(x, z, col) { const b = mesh(sphG(.5, 12, 8), mat(col, { flat: true }), x, .3, z, staticRoot); b.scale.set(1, .62, 1); const t = mesh(sphG(.32, 10, 6), mat(col, { flat: true }), x - .15, .45, z, staticRoot); t.scale.set(1, .8, 1.1); }
function stool(x, z) { mesh(cylG(.2, .2, .07, 8), mat(P.dark, { flat: true }), x, .78, z, staticRoot); [0, 1, 2, 3].forEach(i => { const l = box(.035, .76, .035, mat(P.woodLight), x + Math.cos(i * 1.57 + .78) * .13, .38, z + Math.sin(i * 1.57 + .78) * .13, staticRoot); });
  box(.3, .03, .03, mat(P.woodLight), x, .3, z, staticRoot, false); }

/* ---------- room layout ---------- */
const SPOTS = {};   // nama -> [{x,z,yaw,pose,used}]
const addSpot = (k, x, z, yaw, pose) => (SPOTS[k] = SPOTS[k] || []).push({ x, z, yaw, pose, used: null });
const LABELS = [];  // label zona/ruang (DOM)
const addLabel = (x, y, z, text, sub, cls, color) => LABELS.push({ x, y, z, text, sub, cls, color, el: null });
function buildRoom() {
  // feature wall logo board (Digicorner) di dinding utara
  digicornerLogo = new Image();
  digicornerLogo.src = '/static/logo_digicorner.png';
  digicornerLogo.onload = () => { drawCorkboard(); };
  cbTex = canvasTex(1024, 512, (g, w, h) => { g.fillStyle = '#ffffff'; g.fillRect(0, 0, w, h); });
  box(2.8, 1.3, .06, mat('#2d3748'), 13, 2.1, .16, staticRoot, false);
  const digiMesh = new THREE.Mesh(new THREE.PlaneGeometry(2.68, 1.18), new THREE.MeshBasicMaterial({ map: cbTex, toneMapped: false }));
  digiMesh.position.set(13, 2.1, .2);
  scene.add(digiMesh);
  const bs = new THREE.Group(); bs.position.set(16, 0, .35); const bm = mat('#d9c6a5', { flat: true });
  [0, .55, 1.1, 1.65, 2.2].forEach(y => box(2, .05, .5, bm, 0, y + .05, 0, bs)); box(.05, 2.25, .5, bm, -1, 1.12, 0, bs); box(.05, 2.25, .5, bm, 1, 1.12, 0, bs); box(2, 2.25, .03, bm, 0, 1.12, -.24, bs);
  const br = rng(9); [0, .55, 1.1, 1.65].forEach(y => { let x = -.9; while (x < .8) { const bw = .06 + br() * .08, bh = .3 + br() * .15; box(bw, bh, .3, mat(['#7a3b2e', '#2f4f6f', '#c9a227', '#3e6b48', '#8b8f96'][Math.floor(br() * 5)]), x + bw / 2, y + .08 + bh / 2, 0, bs, false); x += bw + .01; if (br() > .85) x += .25; } });
  staticRoot.add(bs); block(15, 0, 17, .7);
  // feature wall logo board (Brandstoria Season 2) di dinding barat
  brandstoriaLogo = new Image();
  brandstoriaLogo.src = '/static/logo_brandstoria.png';
  brandstoriaLogo.onload = () => { drawWhiteboard(); };
  wbTex = canvasTex(1024, 512, (g, w, h) => { g.fillStyle = '#ffffff'; g.fillRect(0, 0, w, h); });
  box(.06, 1.5, 3.4, mat('#2d3748'), .16, 1.75, 7.2, staticRoot, false);
  const brandMesh = new THREE.Mesh(new THREE.PlaneGeometry(3.25, 1.38), new THREE.MeshBasicMaterial({ map: wbTex, toneMapped: false })); brandMesh.position.set(.2, 1.75, 7.2); brandMesh.rotation.y = Math.PI / 2; scene.add(brandMesh);
  addSpot('board', 1.25, 6.7, -Math.PI / 2, 'stand'); addSpot('board', 1.25, 7.7, -Math.PI / 2, 'stand');
  // jam dinding (waktu WIB sungguhan)
  const clk = new THREE.Group(); clk.position.set(18.1, 2.45, .2); mesh(cylG(.42, .42, .06, 28), mat('#2d3136'), 0, 0, 0, clk, false).rotation.x = Math.PI / 2;
  mesh(cylG(.37, .37, .07, 28), mat('#f7f6f2'), 0, 0, .005, clk, false).rotation.x = Math.PI / 2;
  clockH = box(.035, .2, .02, mat('#222'), 0, .1, .05, null, false); clockM = box(.025, .3, .02, mat('#222'), 0, .15, .06, null, false);
  const hp = new THREE.Group(), mp = new THREE.Group(); hp.add(clockH); mp.add(clockM); clk.add(hp, mp); clockHands = [hp, mp]; scene.add(clk);
  // pojok kopi
  const cm = mat('#f1efe9'), cb = mat('#d8c6a8', { flat: true });
  box(5, .95, .8, cb, 22, .475, .55, staticRoot); box(5.1, .06, .86, cm, 22, .98, .55, staticRoot);
  box(.45, .55, .4, mat('#30343a'), 20.2, 1.29, .45, staticRoot); box(.36, .12, .3, mat('#c9ccd1'), 20.2, 1.62, .45, staticRoot); mesh(cylG(.05, .04, .08, 10), mat('#fff'), 20.2, 1.06, .62, staticRoot, false);
  mesh(cylG(.05, .04, .1, 10), mat('#c0392b'), 21.4, 1.06, .5, staticRoot, false); mesh(cylG(.05, .04, .1, 10), mat('#2e7d5b'), 21.6, 1.06, .62, staticRoot, false);
  box(.5, .3, .35, mat('#a77b4f'), 23, 1.16, .45, staticRoot); const cp = plant(24, .5, .5); cp.position.y = 1.0;
  box(.9, 2, .75, mat('#e9eaec'), 25.3, 1, .5, staticRoot); box(.03, .5, .03, mat('#9aa1a8'), 24.9, 1.3, .89, staticRoot, false);
  block(19.4, 0, 25.8, 1.0);
  stool(20.8, 1.75); stool(22.1, 1.75); stool(23.4, 1.75);
  addSpot('coffee', 20.8, 2.25, Math.PI, 'stool'); addSpot('coffee', 22.1, 2.25, Math.PI, 'stool'); addSpot('coffee', 23.4, 2.25, Math.PI, 'stool');
  addSpot('coffee', 19.5, 1.55, Math.PI * 1.1, 'coffee'); addSpot('coffee', 24.6, 1.75, Math.PI * .85, 'coffee');
  plant(27.3, .8, 1.1);
  addLabel(22, 2.7, .6, '☕ pojok kopi', '', 'room');
  // ruang rapat: dinding kaca, meja panjang, TV
  const gm = new THREE.MeshStandardMaterial({ color: '#cfe6ee', transparent: true, opacity: .16, roughness: .1, metalness: .1, depthWrite: false });
  const fm = mat('#1f2328');
  const glassX = (x0, x1, z) => { const p = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0, 2.5), gm); p.position.set((x0 + x1) / 2, 1.25, z); scene.add(p);
    box(x1 - x0, .07, .07, fm, (x0 + x1) / 2, 2.5, z, staticRoot); box(x1 - x0, .05, .05, fm, (x0 + x1) / 2, .03, z, staticRoot, false); const n = Math.max(1, Math.round((x1 - x0) / 2.6)); for (let k = 0; k <= n; k++) box(.07, 2.5, .07, fm, x0 + (x1 - x0) * k / n, 1.25, z, staticRoot); block(x0, z - .08, x1, z + .08); };
  const glassZ = (z0, z1, x) => { const p = new THREE.Mesh(new THREE.PlaneGeometry(z1 - z0, 2.5), gm); p.position.set(x, 1.25, (z0 + z1) / 2); p.rotation.y = Math.PI / 2; scene.add(p);
    box(.07, .07, z1 - z0, fm, x, 2.5, (z0 + z1) / 2, staticRoot); box(.05, .05, z1 - z0, fm, x, .03, (z0 + z1) / 2, staticRoot, false); const n = Math.max(1, Math.round((z1 - z0) / 2.6)); for (let k = 0; k <= n; k++) box(.07, 2.5, .07, fm, x, 1.25, z0 + (z1 - z0) * k / n, staticRoot); block(x - .08, z0, x + .08, z1); };
  glassX(18.6, 27.9, 5.0); glassZ(7.0, 19.9, 18.6); glassZ(5.0, 5.6, 18.6);
  const rug = mesh(new THREE.PlaneGeometry(8.4, 13.8), new THREE.MeshStandardMaterial({ map: rugTex('#e2ddd3'), roughness: 1 }), 23.3, .012, 12.6, staticRoot, false, true); rug.rotation.x = -Math.PI / 2;
  box(1.8, .08, 7.6, mat('#4a3427'), 23.3, .76, 12.2, staticRoot); box(.5, .7, 6.4, mat('#2c2f34'), 23.3, .37, 12.2, staticRoot);
  block(22.4, 8.4, 24.2, 16.0);
  mesh(cylG(.14, .16, .05, 16), mat('#2c2f34'), 23.3, .82, 12.2, staticRoot, false);
  for (let i = 0; i < 6; i++) { const z = 9.0 + i * 1.2; officeChair(21.75, z, Math.PI / 2); officeChair(24.85, z, -Math.PI / 2); addSpot('meet', 21.75, z, Math.PI / 2, 'meet'); addSpot('meet', 24.85, z, -Math.PI / 2, 'meet');
    if (i % 2 === 0) { mesh(cylG(.04, .035, .09, 10), mat('#e5e7eb'), 22.7, .85, z, staticRoot, false); mesh(cylG(.04, .035, .09, 10), mat('#e5e7eb'), 23.9, .85, z + .6, staticRoot, false); } }
  officeChair(23.3, 16.7, Math.PI); addSpot('meet', 23.3, 16.7, Math.PI, 'meet');
  officeChair(23.3, 7.7, 0); addSpot('meet', 23.3, 7.7, 0, 'meet');
  for (let i = 0; i < 4; i++) addSpot('meet', 19.5, 9.2 + i * 1.5, Math.PI / 2, 'stand');
  for (let i = 0; i < 6; i++) addSpot('meet', 20.4 + i * 1.25, 18.6, Math.PI, 'stand');
  box(3.6, 2.05, .1, mat('#15181d'), 23.3, 1.75, 5.25, staticRoot);
  tvTex = canvasTex(640, 360, (g, w, h) => { g.fillStyle = '#10264f'; g.fillRect(0, 0, w, h); });
  const tv = new THREE.Mesh(new THREE.PlaneGeometry(3.45, 1.92), new THREE.MeshBasicMaterial({ map: tvTex, toneMapped: false })); tv.position.set(23.3, 1.75, 5.31); scene.add(tv);
  box(.5, .3, .3, mat('#2c2f34'), 23.3, .15, 5.25, staticRoot);
  addLabel(19.8, 2.7, 5.6, '🗓 Ruang Rapat', '', 'room');
  plant(27.4, 5.7, 1.1); plant(27.4, 19.4, 1.2); plant(19.2, 19.4, 1);
  // lounge
  const lr = mesh(new THREE.PlaneGeometry(7.6, 4.6), new THREE.MeshStandardMaterial({ map: rugTex('#d9e4df'), roughness: 1 }), 4.8, .012, 17.3, staticRoot, false, true); lr.rotation.x = -Math.PI / 2;
  sofa(1.15, 17.3, Math.PI / 2, 3.4); block(.5, 15.6, .95, 19.0);
  addSpot('sofa', 1.55, 16.3, Math.PI / 2, 'sofa'); addSpot('sofa', 1.55, 17.3, Math.PI / 2, 'sofa'); addSpot('sofa', 1.55, 18.3, Math.PI / 2, 'sofa');
  armchair(5.9, 17.3, -Math.PI / 2); block(6.2, 16.8, 6.4, 17.8); addSpot('sofa', 5.55, 17.3, -Math.PI / 2, 'sofa');
  box(1.4, .05, .8, mat(P.woodLight), 3.5, .42, 17.3, staticRoot); [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([a, b]) => box(.05, .4, .05, mat(P.woodLight), 3.5 + a * .62, .2, 17.3 + b * .33, staticRoot, false));
  block(2.8, 16.9, 4.2, 17.7);
  box(.42, .02, .3, mat('#2d3136'), 3.2, .46, 17.25, staticRoot, false); const lid = box(.42, .3, .02, mat('#2d3136'), 3.2, .6, 17.1, staticRoot, false); lid.rotation.x = -.35;
  beanBag(8.1, 19.1, '#e3b341'); beanBag(8.2, 15.9, '#7fae8a'); beanBag(7.0, 18.0, '#d9774e');
  addSpot('beanbag', 7.85, 18.95, -Math.PI * .6, 'beanbag'); addSpot('beanbag', 7.95, 15.85, -Math.PI * .4, 'beanbag');
  const pz = new THREE.Group(); pz.position.set(7.2, 0, 17.0); box(.5, .05, .5, mat('#c9a57a'), 0, .03, 0, pz); const pl = box(.5, .02, .5, mat('#c9a57a'), 0, .27, -.24, pz); pl.rotation.x = -1.2;
  mesh(cylG(.21, .21, .03, 16), mat('#e2a64a'), 0, .07, 0, pz, false); const pr = rng(3); for (let i = 0; i < 7; i++) mesh(cylG(.035, .035, .02, 8), mat('#b5341f'), (pr() - .5) * .28, .09, (pr() - .5) * .28, pz, false);
  staticRoot.add(pz);
  floorLamp(.7, 19.3); plant(9.4, 19.4, 1.1); plant(.7, .7, 1.2); plant(.7, 14.3, .9); plant(19.2, .9, .9); plant(17.6, 19.4, 1);
  floorLamp(5.8, .55);
  addLabel(3.4, 1.4, 19.3, '🛋 lounge', '', 'room');
  // koridor utama ke Ruang Komando
  plant(17.2, 16.8, 1.0);
  // jendela (lihat pemandangan luar gedung)
  addSpot('window', 1.0, 3.5, Math.PI / 2, 'stand');     // jendela barat Digicorner
  addSpot('window', 1.0, 11.5, Math.PI / 2, 'stand');    // jendela barat Brandstoria
  addSpot('window', 1.0, 15.5, Math.PI / 2, 'stand');    // jendela barat Lounge
  addSpot('window', 3.5, 1.0, Math.PI, 'stand');         // jendela utara Digicorner barat
  addSpot('window', 8.5, 1.0, Math.PI, 'stand');         // jendela utara Digicorner tengah
  addSpot('window', 26.0, 1.2, Math.PI, 'stand');        // jendela utara pojok kopi
  addSpot('window', 27.0, 3.2, -Math.PI / 2, 'stand');   // jendela timur pojok kopi
  addSpot('window', 27.0, 8.5, -Math.PI / 2, 'stand');   // jendela timur ruang rapat utara
  addSpot('window', 27.0, 13.5, -Math.PI / 2, 'stand');  // jendela timur ruang rapat tengah
  addSpot('window', 27.0, 18.0, -Math.PI / 2, 'stand');  // jendela timur ruang rapat selatan
  addSpot('window', 1.0, 23.5, Math.PI / 2, 'stand');    // jendela barat Ruang Komando
  addSpot('window', 27.0, 23.5, -Math.PI / 2, 'stand');  // jendela timur Ruang Komando
  addSpot('window', 12.0, 26.0, 0, 'stand');             // jendela selatan Ruang Komando kiri
  addSpot('window', 14.0, 26.0, 0, 'stand');             // jendela selatan Ruang Komando tengah
  addSpot('window', 16.0, 26.0, 0, 'stand');             // jendela selatan Ruang Komando kanan
  // gantungan jaket di dalam dekat pintu ruang rapat (keluar dari lorong utama)
  const cr = new THREE.Group(); cr.position.set(19.2, 0, 6.2); mesh(cylG(.025, .03, 1.75, 6), mat(P.woodLight), 0, .88, 0, cr);
  for (let i = 0; i < 4; i++) { const l = box(.03, .5, .03, mat(P.woodLight), Math.sin(i * 1.57) * .14, .16, Math.cos(i * 1.57) * -.14, cr); l.rotation.set(.5 * Math.cos(i * 1.57), 0, .5 * Math.sin(i * 1.57)); }
  for (let i = 0; i < 4; i++) { const h = box(.03, .3, .03, mat(P.woodLight), Math.sin(i * 1.57) * .1, 1.65, Math.cos(i * 1.57) * .1, cr); h.rotation.set(Math.cos(i * 1.57) * .6, 0, -Math.sin(i * 1.57) * .6); }
  staticRoot.add(cr); block(19.0, 6.0, 19.4, 6.4);
}
let wbTex, cbTex, tvTex, clockH, clockM, clockHands = [], brandstoriaLogo = null, digicornerLogo = null;

/* ---------- area divisi (dibangun saat data agen tiba) ---------- */
const DESKS = {};          // agen -> {x,z,seat:{x,z},screen}
let built = false;
function buildDivisionWalls() {
  const gm = new THREE.MeshStandardMaterial({ color: '#cfe6ee', transparent: true, opacity: .15, roughness: .1, metalness: .1, depthWrite: false });
  const fm = mat('#1f2328');

  const pWallX = (x0, x1, z, topColor) => {
    const len = x1 - x0, cx = (x0 + x1) / 2;
    const p = new THREE.Mesh(new THREE.PlaneGeometry(len, 2.5), gm);
    p.position.set(cx, 1.25, z);
    scene.add(p);
    box(len, .08, .08, mat(topColor), cx, 2.5, z, staticRoot);
    box(len, .05, .05, fm, cx, .03, z, staticRoot, false);
    const n = Math.max(1, Math.round(len / 2.6));
    for (let k = 0; k <= n; k++) box(.07, 2.5, .07, fm, x0 + len * k / n, 1.25, z, staticRoot);
    block(x0, z - .12, x1, z + .12);
  };

  const pWallZ = (z0, z1, x, topColor) => {
    const len = z1 - z0, cz = (z0 + z1) / 2;
    const p = new THREE.Mesh(new THREE.PlaneGeometry(len, 2.5), gm);
    p.position.set(x, 1.25, cz);
    p.rotation.y = Math.PI / 2;
    scene.add(p);
    box(.08, .08, len, mat(topColor), x, 2.5, cz, staticRoot);
    box(.05, .05, len, fm, x, .03, cz, staticRoot, false);
    const n = Math.max(1, Math.round(len / 2.6));
    for (let k = 0; k <= n; k++) box(.07, 2.5, .07, fm, x, 1.25, z0 + len * k / n, staticRoot);
    block(x - .12, z0, x + .12, z1);
  };

  const doorZ = (z0, z1, x, topColor) => {
    const cz = (z0 + z1) / 2, len = z1 - z0;
    box(.08, .08, len, mat(topColor), x, 2.5, cz, staticRoot);
    box(.07, 2.5, .07, fm, x, 1.25, z0, staticRoot);
    box(.07, 2.5, .07, fm, x, 1.25, z1, staticRoot);
    const doorLeaf = new THREE.Mesh(new THREE.PlaneGeometry(.95, 2.2), gm);
    doorLeaf.position.set(x + .35, 1.15, z1 - .4);
    doorLeaf.rotation.y = Math.PI * .35;
    scene.add(doorLeaf);
    const dh = box(.03, .2, .03, mat('#d1d5db'), x + .55, 1.05, z1 - .2, null, false);
    scene.add(dh);
  };

  const doorX = (x0, x1, z, topColor) => {
    const cx = (x0 + x1) / 2, len = x1 - x0;
    box(len, .08, .08, mat(topColor), cx, 2.5, z, staticRoot);
    box(.07, 2.5, .07, fm, x0, 1.25, z, staticRoot);
    box(.07, 2.5, .07, fm, x1, 1.25, z, staticRoot);
    const doorLeaf1 = new THREE.Mesh(new THREE.PlaneGeometry(.95, 2.2), gm);
    doorLeaf1.position.set(x0 + .45, 1.15, z + .35);
    doorLeaf1.rotation.y = Math.PI * .2;
    scene.add(doorLeaf1);
    const dh1 = box(.03, .2, .03, mat('#d1d5db'), x0 + .45, 1.05, z + .55, null, false);
    scene.add(dh1);
    const doorLeaf2 = new THREE.Mesh(new THREE.PlaneGeometry(.95, 2.2), gm);
    doorLeaf2.position.set(x1 - .45, 1.15, z + .35);
    doorLeaf2.rotation.y = -Math.PI * .2;
    scene.add(doorLeaf2);
    const dh2 = box(.03, .2, .03, mat('#d1d5db'), x1 - .45, 1.05, z + .55, null, false);
    scene.add(dh2);
  };

  const cDigi = '#dc2626';
  const cBrand = '#ea580c';
  const cKomando = '#0284c7';

  // Digicorner walls
  pWallX(1.5, 17.2, 1.8, cDigi);
  pWallZ(1.8, 8.45, 1.5, cDigi);
  pWallX(1.5, 17.2, 8.45, cDigi);
  pWallZ(1.8, 6.7, 17.2, cDigi);
  doorZ(6.7, 8.45, 17.2, cDigi);

  // Brandstoria walls
  pWallZ(8.45, 15.1, 1.5, cBrand);
  pWallX(1.5, 17.2, 15.1, cBrand);
  pWallZ(8.45, 13.4, 17.2, cBrand);
  doorZ(13.4, 15.1, 17.2, cBrand);

  // Ruang Komando walls & grand central double doors
  pWallX(1.5, 12.5, 20.2, cKomando);
  doorX(12.5, 15.5, 20.2, cKomando);
  pWallX(15.5, 26.5, 20.2, cKomando);
  pWallZ(20.2, 26.5, 1.5, cKomando);
  pWallZ(20.2, 26.5, 26.5, cKomando);
}

function buildDesks(list) {
  const isOrchestrator = a => a.role === 'orchestrator' || a.division === 'komando';
  const DIGI_DIVS = ['data', 'infra', 'digicorner'];
  const BRAND_DIVS = ['strategi', 'funnel', 'distribusi', 'brandstoria'];

  const orchestratorAgents = [];
  const digiAgents = [];
  const brandAgents = [];

  list.forEach(a => {
    if (isOrchestrator(a)) {
      if (orchestratorAgents.length < 4) orchestratorAgents.push(a);
    } else if (DIGI_DIVS.includes(a.division)) {
      if (digiAgents.length < 12) digiAgents.push(a);
      else if (brandAgents.length < 12) brandAgents.push(a);
    } else {
      if (brandAgents.length < 12) brandAgents.push(a);
      else if (digiAgents.length < 12) digiAgents.push(a);
    }
  });

  const clusterX = [
    { c0: 2.9, c1: 4.9, mid: 3.9 },
    { c0: 8.3, c1: 10.3, mid: 9.3 },
    { c0: 13.7, c1: 15.7, mid: 14.7 },
  ];

  const buildDivDesks = (agentsPool, zRow0, zRow1, divColor) => {
    let deskIdx = 0;
    clusterX.forEach(cluster => {
      const rugY = (zRow0 + zRow1) / 2 + .33;
      const rug = mesh(new THREE.PlaneGeometry(4.2, 5.4), new THREE.MeshStandardMaterial({
        map: rugTex(mixHex('#f3f0e8', divColor, .18)), roughness: 1
      }), cluster.mid, .011, rugY, staticRoot, false, true);
      rug.rotation.x = -Math.PI / 2;

      const slots = [
        { dx: cluster.c0, dz: zRow0, c: 0, r: 0 },
        { dx: cluster.c1, dz: zRow0, c: 1, r: 0 },
        { dx: cluster.c0, dz: zRow1, c: 0, r: 1 },
        { dx: cluster.c1, dz: zRow1, c: 1, r: 1 },
      ];

      slots.forEach(slot => {
        const dk = desk(slot.dx, slot.dz);
        officeChair(slot.dx, slot.dz + .66, Math.PI);
        const a = agentsPool[deskIdx++];
        if (a) {
          DESKS[a.name] = {
            x: slot.dx, z: slot.dz,
            seat: { x: slot.dx, z: slot.dz + .66, yaw: Math.PI },
            visit: { x: slot.dx + .95, z: slot.dz + .95, yaw: -Math.PI * .75 },
            screen: dk.screen
          };
        }
        drawScreen(dk.screen, 'idle');
        if (slot.c === 0) {
          cubicleDivider(cluster.mid, slot.dz, divColor);
        }
      });
    });
  };

  const buildKomandoDesks = (agentsPool) => {
    const cKomando = '#0284c7';
    // Executive solid navy rug with zero white border lines
    const kRugTex = canvasTex(256, 256, (g, w, h) => {
      g.fillStyle = mixHex('#0a1120', cKomando, .25);
      g.fillRect(0, 0, w, h);
      g.strokeStyle = 'rgba(0, 0, 0, 0.35)';
      g.lineWidth = 4;
      g.strokeRect(4, 4, w - 8, h - 8);
    });
    const kRug = mesh(new THREE.PlaneGeometry(24.0, 5.8), new THREE.MeshStandardMaterial({
      map: kRugTex, roughness: .92
    }), 14.0, .011, 23.6, staticRoot, false, true);
    kRug.rotation.x = -Math.PI / 2;

    // 1. Sisi Kiri: 4 Meja Orkestrator (kluster 2x2 rapat & rapi)
    const orchSlots = [
      { dx: 4.5, dz: 22.2 },
      { dx: 7.5, dz: 22.2 },
      { dx: 4.5, dz: 24.8 },
      { dx: 7.5, dz: 24.8 },
    ];

    orchSlots.forEach((slot, idx) => {
      const dk = desk(slot.dx, slot.dz, { w: 1.7, papers: idx === 0 });
      officeChair(slot.dx, slot.dz + .66, Math.PI);
      const a = agentsPool[idx];
      if (a) {
        DESKS[a.name] = {
          x: slot.dx, z: slot.dz,
          seat: { x: slot.dx, z: slot.dz + .66, yaw: Math.PI },
          visit: { x: slot.dx + 1.0, z: slot.dz + .95, yaw: -Math.PI * .75 },
          screen: dk.screen
        };
      }
      drawScreen(dk.screen, a ? 'plan' : 'idle');
    });

    // 2. Sisi Kanan: Meja Owner (Executive Suite & Antrean Persetujuan di dalam Ruang Komando)
    desk(20.8, 23.4, { w: 2.1, papers: true });
    officeChair(20.8, 24.15, 0);
    box(.6, .14, .05, mat('#c9a227'), 20.8, .87, 22.95, staticRoot, false);
    for (let i = 0; i < 6; i++) {
      addSpot('queue', 20.2 - (i % 3) * .75, 22.4 - Math.floor(i / 3) * .8, 0, 'paper');
    }
    addLabel(20.8, 1.7, 23.4, 'Meja Owner', '', 'owner');

    // 3. Tanaman diposisikan di dekat dinding belakang & sudut (area pintu & tengah bersih)
    plant(2.2, 21.0, 1.0);
    plant(25.8, 21.0, 1.0);
    plant(2.2, 25.8, 1.1);
    plant(25.8, 25.8, 1.1);
    plant(11.2, 25.8, 0.95);
    plant(16.8, 25.8, 0.95);
  };

  buildDivDesks(digiAgents, 3.0, 5.9, '#dc2626');
  buildDivDesks(brandAgents, 9.7, 12.6, '#ea580c');
  buildKomandoDesks(orchestratorAgents);
  buildDivisionWalls();

  addLabel(9.3, .05, 5.15, 'DIGICORNER', '', 'division', '#dc2626');
  addLabel(9.3, .05, 11.85, 'BRANDSTORIA', '', 'division', '#ea580c');
  addLabel(14.0, .05, 23.6, 'RUANG KOMANDO', '', 'division', '#0284c7');

  plant(2.0, 2.3, 1.0);
  plant(2.0, 7.9, 0.9);
  plant(16.5, 2.3, 1.0);
  plant(2.0, 9.0, 0.9);
  plant(2.0, 11.7, 0.9);
  plant(2.0, 14.6, 1.0);
  plant(16.5, 9.0, 0.9);

  bakeStatic();
  buildNav();
  built = true;
}

/* gabungkan semua furnitur statis per material -> jauh lebih sedikit draw call */
function bakeStatic() {
  staticRoot.updateMatrixWorld(true);
  const buckets = new Map(), rm = [];
  staticRoot.traverse(o => { if (!o.isMesh || o.userData.dynamic) return;
    const k = o.material.uuid + (o.castShadow ? 'c' : '') + (o.receiveShadow ? 'r' : '');
    const g = (o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone()); g.applyMatrix4(o.matrixWorld);
    if (!g.attributes.uv) g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2));
    if (!buckets.has(k)) buckets.set(k, { m: o.material, c: o.castShadow, r: o.receiveShadow, gs: [] }); buckets.get(k).gs.push(g); rm.push(o); });
  rm.forEach(o => o.parent.remove(o));
  buckets.forEach(b => { let n = 0; b.gs.forEach(g => n += g.attributes.position.count);
    const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), uv = new Float32Array(n * 2); let o = 0;
    b.gs.forEach(g => { pos.set(g.attributes.position.array, o * 3); nor.set(g.attributes.normal.array, o * 3); uv.set(g.attributes.uv.array, o * 2); o += g.attributes.position.count; g.dispose(); });
    const bg = new THREE.BufferGeometry(); bg.setAttribute('position', new THREE.BufferAttribute(pos, 3)); bg.setAttribute('normal', new THREE.BufferAttribute(nor, 3)); bg.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    bg.computeBoundingSphere(); const m = new THREE.Mesh(bg, b.m); m.castShadow = b.c; m.receiveShadow = b.r; m.matrixAutoUpdate = false; scene.add(m); });
}

/* ============================== navigasi (A*) ============================== */
const CELL = .3, NX = Math.ceil(W / CELL), NZ = Math.ceil(D / CELL); let grid;
function buildNav() {
  grid = new Uint8Array(NX * NZ); const inf = .22;
  for (let i = 0; i < NX; i++) for (let j = 0; j < NZ; j++) { const x = (i + .5) * CELL, z = (j + .5) * CELL;
    if (x < .45 || z < .45 || x > W - .45 || z > D - .45) { grid[j * NX + i] = 1; continue; }
    for (const [a, b, c, d] of OBST) if (x > a - inf && x < c + inf && z > b - inf && z < d + inf) { grid[j * NX + i] = 1; break; } }
}
const cellOf = (x, z) => [Math.max(0, Math.min(NX - 1, Math.floor(x / CELL))), Math.max(0, Math.min(NZ - 1, Math.floor(z / CELL)))];
const free = (i, j) => i >= 0 && j >= 0 && i < NX && j < NZ && !grid[j * NX + i];
function nearestFree(i, j) { if (free(i, j)) return [i, j]; for (let r = 1; r < 12; r++) for (let di = -r; di <= r; di++) for (let dj = -r; dj <= r; dj++) if (Math.max(Math.abs(di), Math.abs(dj)) === r && free(i + di, j + dj)) return [i + di, j + dj]; return [i, j]; }
function los(ax, az, bx, bz) { const L = Math.hypot(bx - ax, bz - az), n = Math.ceil(L / (CELL * .5)); for (let k = 1; k < n; k++) { const t = k / n, [i, j] = cellOf(lerp(ax, bx, t), lerp(az, bz, t)); if (!free(i, j)) return false; } return true; }
function rawPath(ax, az, bx, bz) {
  if (!grid) return [{ x: bx, z: bz }];
  const [si, sj] = nearestFree(...cellOf(ax, az)), [ti, tj] = nearestFree(...cellOf(bx, bz));
  const N = NX * NZ, gS = new Float32Array(N).fill(1e9), came = new Int32Array(N).fill(-1), closed = new Uint8Array(N); const open = [];
  const h = (i, j) => Math.hypot(i - ti, j - tj); const s = sj * NX + si, t = tj * NX + ti; gS[s] = 0; open.push([h(si, sj), s]);
  const nb = [[1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1], [1, 1, 1.414], [1, -1, 1.414], [-1, 1, 1.414], [-1, -1, 1.414]];
  let found = false, it = 0;
  while (open.length && it++ < 20000) { let bi = 0; for (let k = 1; k < open.length; k++) if (open[k][0] < open[bi][0]) bi = k; const [, c] = open.splice(bi, 1)[0];
    if (c === t) { found = true; break; } if (closed[c]) continue; closed[c] = 1; const ci = c % NX, cj = (c / NX) | 0;
    for (const [di, dj, w] of nb) { const ni = ci + di, nj = cj + dj; if (!free(ni, nj) || (di && dj && (!free(ci + di, cj) || !free(ci, cj + dj)))) continue;
      const n = nj * NX + ni, ng = gS[c] + w; if (ng < gS[n]) { gS[n] = ng; came[n] = c; open.push([ng + h(ni, nj), n]); } } }
  if (!found) return [];
  const cells = []; for (let c = t; c !== -1; c = came[c]) cells.push(c); cells.reverse();
  const pts = cells.map(c => ({ x: (c % NX + .5) * CELL, z: (((c / NX) | 0) + .5) * CELL }));
  const out = [{ x: ax, z: az }]; let k = 0; while (k < pts.length - 1) { let far = k + 1; for (let m = pts.length - 1; m > k + 1; m--) if (los(pts[k].x, pts[k].z, pts[m].x, pts[m].z)) { far = m; break; } out.push(pts[far]); k = far; }
  out.push({ x: bx, z: bz }); return out.slice(1);
}

const DOORS = {
  digi: {
    inner: { x: 15.8, z: 7.55 },
    door:  { x: 17.2, z: 7.55 },
    outer: { x: 18.1, z: 7.55 },
  },
  brand: {
    inner: { x: 15.8, z: 14.25 },
    door:  { x: 17.2, z: 14.25 },
    outer: { x: 18.1, z: 14.25 },
  },
  komando: {
    inner: { x: 14.0, z: 21.2 },
    door:  { x: 14.0, z: 20.2 },
    outer: { x: 14.0, z: 19.0 },
  }
};

const inDigi = (x, z) => x >= 1.4 && x <= 17.25 && z >= 1.7 && z <= 8.45;
const inBrand = (x, z) => x >= 1.4 && x <= 17.25 && z > 8.45 && z <= 15.2;
const inKomando = (x, z) => x >= 1.4 && x <= 26.6 && z > 20.1 && z <= 26.8;
const quadOf = (x, z) => (inDigi(x, z) ? 'digi' : (inBrand(x, z) ? 'brand' : (inKomando(x, z) ? 'komando' : 'outside')));

function findPath(ax, az, bx, bz) {
  const qA = quadOf(ax, az), qB = quadOf(bx, bz);
  const concat = (...lists) => {
    const res = [];
    lists.forEach(list => {
      (list || []).forEach(pt => {
        if (!res.length || Math.hypot(res[res.length - 1].x - pt.x, res[res.length - 1].z - pt.z) > 0.2) {
          res.push(pt);
        }
      });
    });
    return res;
  };

  if (qA === qB) return rawPath(ax, az, bx, bz);

  const dA = DOORS[qA];
  const dB = DOORS[qB];

  if (dA && !dB) {
    const p1 = rawPath(ax, az, dA.inner.x, dA.inner.z);
    const p2 = rawPath(dA.outer.x, dA.outer.z, bx, bz);
    return concat(p1, [dA.door, dA.outer], p2);
  }

  if (!dA && dB) {
    const p1 = rawPath(ax, az, dB.outer.x, dB.outer.z);
    const p2 = rawPath(dB.inner.x, dB.inner.z, bx, bz);
    return concat(p1, [dB.door, dB.inner], p2);
  }

  if (dA && dB) {
    const p1 = rawPath(ax, az, dA.inner.x, dA.inner.z);
    const pHall = rawPath(dA.outer.x, dA.outer.z, dB.outer.x, dB.outer.z);
    const p2 = rawPath(dB.inner.x, dB.inner.z, bx, bz);
    return concat(p1, [dA.door, dA.outer], pHall, [dB.door, dB.inner], p2);
  }

  return rawPath(ax, az, bx, bz);
}

/* ============================== karakter ============================== */
const SKIN = ['#f1c9a5', '#e5b48c', '#d39a6a', '#b77a4b', '#8d5a3b'];
const SUIT = ['#2b2f36', '#1f2a44', '#3a3f46', '#23412f', '#5a1f2a', '#26272b', '#46505f', '#5b4a3c', '#33415c', '#3d2f4f'];
const HAIR = ['#2a1d17', '#1b1714', '#4a3022', '#6b4630', '#2e2622', '#111'];
function makeChar(a, idx) {
  const r = rng(hash(a.name) + 3), look = { skin: SKIN[Math.floor(r() * SKIN.length)], suit: SUIT[(hash(a.name) >>> 3) % SUIT.length], hair: HAIR[Math.floor(r() * HAIR.length)],
    style: Math.floor(r() * 6), glasses: r() > .7, headset: r() > .82, tie: a.color || '#c0392b' };
  const root = new THREE.Group(), J = {};
  const skin = mat(look.skin), suit = mat(look.suit), pants = mat(mixHex(look.suit, '#000', .25)), shoe = mat('#1a1a1a'), shirt = mat('#f4f4f2');
  const hips = new THREE.Group(); hips.position.y = .9; root.add(hips); J.hips = hips;
  box(.32, .16, .2, pants, 0, 0, 0, hips);
  const leg = s => { const l = new THREE.Group(); l.position.set(s * .09, -.04, 0); hips.add(l); mesh(capG(.075, .28), pants, 0, -.2, 0, l);
    const k = new THREE.Group(); k.position.y = -.42; l.add(k); mesh(capG(.066, .3), pants, 0, -.19, 0, k); box(.11, .07, .24, shoe, 0, -.4, .05, k); return [l, k]; };
  [J.legL, J.kneeL] = leg(-1); [J.legR, J.kneeR] = leg(1);
  const torso = new THREE.Group(); torso.position.y = .06; hips.add(torso); J.torso = torso;
  const body = mesh(capG(.17, .26, 10), suit, 0, .28, 0, torso); body.scale.set(1.12, 1, .78);
  const tri = new THREE.Shape(); tri.moveTo(-.075, .1); tri.lineTo(.075, .1); tri.lineTo(0, -.12); tri.lineTo(-.075, .1);
  const v = new THREE.Mesh(G('vneck', () => new THREE.ShapeGeometry(tri)), shirt); v.position.set(0, .42, .136); torso.add(v);
  box(.035, .17, .012, mat(look.tie), 0, .38, .142, torso, false);
  mesh(cylG(.06, .065, .1, 8), skin, 0, .56, 0, torso, false);
  const head = new THREE.Group(); head.position.y = .74; torso.add(head); J.head = head;
  const hd = mesh(sphG(.17, 16, 12), skin, 0, 0, 0, head); hd.scale.set(1, 1.06, 1);
  mesh(sphG(.022, 6, 5), mat('#1b1b1b'), -.06, .02, .155, head, false); mesh(sphG(.022, 6, 5), mat('#1b1b1b'), .06, .02, .155, head, false);
  mesh(sphG(.03, 6, 5), skin, -.17, 0, 0, head, false); mesh(sphG(.03, 6, 5), skin, .17, 0, 0, head, false);
  const hm = mat(look.hair);
  const cap = (tl) => { const c = mesh(new THREE.SphereGeometry(.18, 16, 10, 0, Math.PI * 2, 0, tl), hm, 0, .015, -.012, head); c.scale.set(1.02, 1.08, 1.05); return c; };
  switch (look.style) {
    case 0: cap(Math.PI * .42); break;
    case 1: cap(Math.PI * .45); mesh(sphG(.075, 10, 8), hm, 0, .13, -.13, head); break;
    case 2: cap(Math.PI * .47); box(.3, .32, .1, hm, 0, -.1, -.11, head); break;
    case 3: { cap(Math.PI * .52); const f = box(.3, .06, .08, hm, 0, .1, .12, head); f.rotation.x = .3; break; }
    case 4: { cap(Math.PI * .4); for (let i = 0; i < 6; i++) mesh(sphG(.05, 6, 5), hm, Math.cos(i) * .12, .1 + (i % 2) * .03, Math.sin(i) * .1 - .02, head); break; }
    default: { cap(Math.PI * .38); break; }
  }
  if (look.glasses) { const gm = mat('#1b1b1b'); [-1, 1].forEach(s => { const t = mesh(G('glass', () => new THREE.TorusGeometry(.04, .009, 6, 14)), gm, s * .062, .02, .165, head, false); });
    box(.04, .01, .01, gm, 0, .025, .168, head, false); }
  if (look.headset) { const t = mesh(G('hs', () => new THREE.TorusGeometry(.185, .015, 6, 18, Math.PI)), mat('#2b2b2b'), 0, .02, 0, head, false); t.rotation.z = 0; }
  const arm = s => { const sh = new THREE.Group(); sh.position.set(s * .215, .47, 0); torso.add(sh); mesh(capG(.06, .2), suit, 0, -.15, 0, sh);
    const el = new THREE.Group(); el.position.y = -.3; sh.add(el); mesh(capG(.053, .18), suit, 0, -.13, 0, el); const hand = mesh(sphG(.055, 8, 6), skin, 0, -.28, 0, el, false); return [sh, el, hand]; };
  let hl, hr; [J.armL, J.elbL, hl] = arm(-1); [J.armR, J.elbR, hr] = arm(1);
  const props = {};
  props.mug = mesh(cylG(.045, .04, .1, 10), mat('#ffffff'), 0, -.31, .05, J.elbR, false);
  props.phone = box(.07, .13, .015, mat('#111'), 0, -.31, .05, J.elbR, false);
  props.paper = box(.2, .02, .26, mat('#fbfaf4'), 0, -.32, .08, J.elbR, false); props.paper.rotation.x = -.6;
  props.pizza = mesh(G('slice', () => new THREE.ConeGeometry(.08, .16, 3)), mat('#e2a64a'), 0, -.33, .06, J.elbR, false);
  Object.values(props).forEach(p => p.visible = false);
  const hit = new THREE.Mesh(boxG(.6, 1.8, .6), G('hitmat', () => new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false }))); hit.position.y = .9; hit.userData.agent = a.name; root.add(hit);
  const ring = mesh(G('ring', () => new THREE.RingGeometry(.36, .44, 28)), new THREE.MeshBasicMaterial({ color: '#ffd54a', transparent: true, opacity: .9 }), 0, .02, 0, root, false, false);
  ring.rotation.x = -Math.PI / 2; ring.visible = false;
  root.traverse(o => { if (o.isMesh && o !== hit && o !== ring) o.castShadow = true; });
  dyn.add(root);
  return { a: a.name, root, J, props, hit, ring, cur: {}, pose: 'stand', path: [], x: 0, z: 0, yaw: Math.PI, goalKey: '', spot: null, idle: { kind: 'desk', until: 0, next: 0 }, t0: Math.random() * 10 };
}
const CH = {};
const HIT = [];
function poseTarget(p, t, c) {
  const s = Math.sin, base = { hipsY: .9, hipsRx: 0, torso: 0, legL: 0, legR: 0, kneeL: 0, kneeR: 0, armLx: 0, armRx: 0, armLz: .07, armRz: -.07, elbL: -.1, elbR: -.1, headY: 0, headX: 0 };
  const sit = { hipsY: .52, legL: -1.52, legR: -1.52, kneeL: 1.5, kneeR: 1.5 };
  let q = { ...base };
  switch (p) {
    case 'walk': { const w = t * 7.5; Object.assign(q, { hipsY: .9 + Math.abs(s(w)) * .03, legL: s(w) * .55, legR: -s(w) * .55, kneeL: Math.max(0, -s(w)) * .8 + .1, kneeR: Math.max(0, s(w)) * .8 + .1,
      armLx: -s(w) * .45, armRx: s(w) * .45, elbL: -.25, elbR: -.25, torso: .04 }); break; }
    case 'sit': Object.assign(q, sit, { torso: -.08, armLx: -.55, armRx: -.55, elbL: -.7, elbR: -.7, headX: .05 + s(t * .3) * .05, headY: s(t * .23) * .25 }); break;
    case 'type': Object.assign(q, sit, { torso: .1, armLx: -1.0 + s(t * 13) * .04, armRx: -1.0 + s(t * 11 + 1) * .04, elbL: -.7 + s(t * 17) * .08, elbR: -.7 + s(t * 15 + 2) * .08, armLz: .18, armRz: -.18, headX: .08 }); break;
    case 'mouse': Object.assign(q, sit, { torso: .08, armLx: -.9, armRx: -1.0, elbL: -.8, elbR: -.6 + s(t * 3) * .06, armRz: -.3 + s(t * 2) * .05, armLz: .15, headX: .06, headY: s(t * .5) * .08 }); break;
    case 'think': Object.assign(q, sit, { torso: .1, armLx: -.9, elbL: -.7, armLz: .15, armRx: -1.25, elbR: -2.3, armRz: -.25, headX: .05, headY: -.15 }); break;
    case 'phone': Object.assign(q, sit, { torso: -.05, armRx: -1.25, elbR: -1.75, armRz: -.25, armLx: -.6, elbL: -.8, headX: .3 }); break;
    case 'error': Object.assign(q, sit, { torso: -.12, armLx: -2.7, armRx: -2.7, armLz: .55, armRz: -.55, elbL: -1.5, elbR: -1.5, headY: s(t * 2) * .3 }); break;
    case 'meet': Object.assign(q, sit, { torso: .06, armLx: -.75, armRx: -.75, elbL: -.75, elbR: -.75, armLz: .2, armRz: -.2, headY: s(t * .4 + c.t0) * .45 }); break;
    case 'sofa': Object.assign(q, sit, { hipsY: .5, torso: -.28, armRx: -1.1, elbR: -1.6, armRz: -.2, armLx: -.4, elbL: -.6, headX: .25 }); break;
    case 'stool': Object.assign(q, { hipsY: .86, legL: -1.3, legR: -1.3, kneeL: 1.55, kneeR: 1.55, armRx: -.9 - Math.max(0, s(t * .8)) * .6, elbR: -1.5 - Math.max(0, s(t * .8)) * .7, armLx: -.6, elbL: -.8, torso: .05 }); break;
    case 'coffee': { const sip = Math.max(0, s(t * .7)); Object.assign(q, { armRx: -.9 - sip * .55, elbR: -1.4 - sip * .9, armRz: -.15, headX: -sip * .15, armLz: .1 }); break; }
    case 'paper': Object.assign(q, { armRx: -.75, elbR: -1.0, armLx: -.6, elbL: -.9, headX: .15, headY: s(t * .3) * .2 }); break;
    case 'talk': Object.assign(q, { armRx: -.6 + s(t * 2.4) * .35, elbR: -1.1, armLx: -.3, elbL: -.4, headY: s(t * 1.2) * .15 }); break;
    case 'crouch': Object.assign(q, { hipsY: .48, legL: -1.85, legR: -1.6, kneeL: 2.3, kneeR: 2.2, torso: .55, armRx: -1.2 + s(t * 4) * .15, elbR: -.25, armLx: -.4, elbL: -.5, headX: .35 }); break;
    case 'beanbag': { const e = Math.max(0, s(t * .9)); Object.assign(q, { hipsY: .38, legL: -1.25, legR: -1.15, kneeL: .7, kneeR: .9, torso: -.38, armRx: -1.2 - e * .5, elbR: -1.5 - e * .6, armRz: -.2, armLx: -.3, elbL: -.4, headX: .1 }); break; }
    case 'stand': Object.assign(q, { headY: s(t * .25 + c.t0) * .3, headX: -.05 }); break;
  }
  return q;
}
function applyPose(c, dt, t) {
  const q = poseTarget(c.pose, t + c.t0, c), k = 1 - Math.exp(-dt * (c.pose === 'walk' ? 18 : 9)), J = c.J;
  for (const key in q) c.cur[key] = c.cur[key] == null ? q[key] : lerp(c.cur[key], q[key], k);
  const v = c.cur; J.hips.position.y = v.hipsY; J.torso.rotation.x = v.torso; J.legL.rotation.x = v.legL; J.legR.rotation.x = v.legR; J.kneeL.rotation.x = v.kneeL; J.kneeR.rotation.x = v.kneeR;
  J.armL.rotation.x = v.armLx; J.armR.rotation.x = v.armRx; J.armL.rotation.z = v.armLz; J.armR.rotation.z = v.armRz; J.elbL.rotation.x = v.elbL; J.elbR.rotation.x = v.elbR;
  J.head.rotation.y = v.headY; J.head.rotation.x = v.headX;
  const P_ = { mug: ['coffee', 'stool'], phone: ['phone', 'sofa'], paper: ['paper'], pizza: ['beanbag'] };
  for (const p in c.props) c.props[p].visible = P_[p].includes(c.pose);
}

/* ---------- perilaku (mesin keadaan per agen, 0 token) ---------- */
const reserve = (kind, who) => { const L = SPOTS[kind] || []; let s = L.find(x => x.used === who); if (s) return s; s = L.find(x => !x.used); if (s) s.used = who; return s; };
const release = who => Object.values(SPOTS).forEach(L => L.forEach(s => { if (s.used === who) s.used = null; }));
const WORKING = ['thinking', 'tool', 'delegating'];
const POSE_FOR_ACT = { code: 'type', terminal: 'type', doc: 'type', notes: 'type', sop: 'mouse', review: 'mouse', ads: 'mouse', browse: 'mouse', sheet: 'mouse', plan: 'mouse',
  think: 'think', phone: 'phone', talk: 'phone', work: 'type', wait: 'sit', error: 'error', idle: 'sit' };
let awayCount = 0;
function forceAgentAction(agentName, spot, duration = 60, text = '') {
  const c = CH[agentName];
  if (!c) return;
  if (cat.player === c.a && spot !== 'cat') cat.player = null;
  release(c.a);
  c.idle.forced = spot;
  const now = Date.now() / 1000;
  c.idle.forcedUntil = now + duration;
  c.idle.forcedText = text;
  c.idle.kind = spot;
  c.goalKey = '';
  if (spot === 'cat') cat.player = c.a;
  showTip(agentName, text || (spot === 'cat' ? '🐱 Main sama Mochi' : ('🚶 Ke ' + spot)));
}

function decide(c, a, now) {
  const dk = DESKS[a.name]; if (!dk) return null;
  const I = c.idle;

  // Explicit user / tool command for physical 3D action
  if (I.forced) {
    if (now > (I.forcedUntil || 0)) {
      if (cat.player === c.a) cat.player = null;
      release(c.a);
      I.forced = null;
      I.kind = 'desk';
      I.until = now + 15;
    } else {
      if (I.forced === 'cat') {
        cat.player = c.a;
        const p = { x: cat.x + Math.sin(cat.yaw) * .55, z: cat.z + Math.cos(cat.yaw) * .55 };
        return { key: 'cat', x: p.x, z: p.z, yaw: Math.atan2(cat.x - p.x, cat.z - p.z), pose: 'crouch', label: I.forcedText || IDLE_TEXT.cat, act: 'idle', follow: true };
      }
      if (I.forced === 'desk') {
        return { key: 'desk', x: dk.seat.x, z: dk.seat.z, yaw: Math.PI, pose: 'sit', label: I.forcedText || IDLE_TEXT.desk, act: 'idle' };
      }
      const s = reserve(I.forced, c.a);
      if (s) {
        const lbl = I.forcedText || IDLE_TEXT[I.forced === 'coffee' && s.pose === 'stool' ? 'stool' : I.forced] || I.forced;
        return { key: I.forced, x: s.x, z: s.z, yaw: s.yaw, pose: s.pose, label: lbl, act: 'idle' };
      }
    }
  }
  if (a.status !== 'idle' || meeting.active) { if (I.kind !== 'desk') { release(c.a); awayCount = Math.max(0, awayCount - 1); if (cat.player === c.a) cat.player = null; I.kind = 'desk'; } I.until = now + 20 + Math.random() * 40; }
  if (a.status === 'waiting_approval') { const s = queueSpot(c.a); if (s) return { key: 'queue', x: s.x, z: s.z, yaw: s.yaw, pose: 'paper', label: ACT_TEXT.wait, act: 'wait' }; }
  if (a.status === 'delegating' && a.to && DESKS[a.to] && a.to !== a.name) { const v = DESKS[a.to].visit; return { key: 'visit:' + a.to, x: v.x, z: v.z, yaw: v.yaw, pose: 'talk', label: 'ke ' + short(byName[a.to]), act: 'talk' }; }
  if (WORKING.includes(a.status) || a.status === 'chatting' || a.status === 'error') {
    const act = a.status === 'chatting' ? 'phone' : (a.act || 'work');
    return { key: 'desk', x: dk.seat.x, z: dk.seat.z, yaw: Math.PI, pose: POSE_FOR_ACT[act] || 'type', label: ACT_TEXT[act] || 'kerja', act };
  }
  if (meeting.active) { release(c.a); const s = meetSeat(c.a); if (s) return { key: 'meet', x: s.x, z: s.z, yaw: s.yaw, pose: s.pose, label: 'lagi rapat', act: 'idle' }; }
  // siaga: kadang ngopi, main sama Mochi, santai di sofa/bean bag, lihat jendela/papan
  if (now > I.until) {
    if (I.kind !== 'desk') { release(c.a); awayCount = Math.max(0, awayCount - 1); if (cat.player === c.a) cat.player = null; I.kind = 'desk'; I.until = now + 25 + Math.random() * 70; }
    else if (now - (a.since || 0) > 6 && awayCount < 6 && Math.random() < .55) {
      const kinds = ['coffee', 'coffee', 'cat', 'sofa', 'beanbag', 'window', 'board'];
      const k = kinds[Math.floor(Math.random() * kinds.length)];
      if (k === 'cat' ? !catBusy() : reserve(k, c.a)) { I.kind = k; I.until = now + 22 + Math.random() * 35; awayCount++; if (k === 'cat') cat.player = c.a; }
      else I.until = now + 15;
    } else I.until = now + 20 + Math.random() * 60;
  }
  if (I.kind === 'cat') { const p = { x: cat.x + Math.sin(cat.yaw) * .55, z: cat.z + Math.cos(cat.yaw) * .55 }; return { key: 'cat', x: p.x, z: p.z, yaw: Math.atan2(cat.x - p.x, cat.z - p.z), pose: 'crouch', label: IDLE_TEXT.cat, act: 'idle', follow: true }; }
  if (I.kind !== 'desk') { const s = reserve(I.kind, c.a); if (s) return { key: I.kind, x: s.x, z: s.z, yaw: s.yaw, pose: s.pose, label: IDLE_TEXT[I.kind === 'coffee' && s.pose === 'stool' ? 'stool' : I.kind], act: 'idle' }; I.kind = 'desk'; }
  return { key: 'desk', x: dk.seat.x, z: dk.seat.z, yaw: Math.PI, pose: 'sit', label: IDLE_TEXT.desk, act: 'idle' };
}
function meetSeat(name) { const order = [...agents].sort((a, b) => ({ orchestrator: 0, head: 1, sub: 2 }[a.role] ?? 3) - ({ orchestrator: 0, head: 1, sub: 2 }[b.role] ?? 3));
  const i = order.findIndex(a => a.name === name); const L = SPOTS.meet || []; const sides = L.filter(x => x.pose === 'meet').length - 2, idx = i === 0 ? sides : (i <= sides ? i - 1 : i); return L[Math.max(0, Math.min(L.length - 1, idx))]; }
function queueSpot(name) { const w = agents.filter(a => a.status === 'waiting_approval').map(a => a.name); const i = Math.max(0, w.indexOf(name)); return (SPOTS.queue || [])[Math.min(i, (SPOTS.queue || []).length - 1)]; }

function stepChar(c, a, dt, t, now) {
  const g = decide(c, a, now); if (!g) return;
  c.label = g.label; c.act = g.act;
  const gk = g.key + ':' + g.x.toFixed(1) + ',' + g.z.toFixed(1);
  if (gk !== c.goalKey) { const far = Math.hypot(g.x - c.x, g.z - c.z); if (g.follow && c.goalKey.startsWith('cat') && far < 1.2) { c.path = [{ x: g.x, z: g.z }]; }
    else c.path = far > .05 ? findPath(c.x, c.z, g.x, g.z) : []; c.goalKey = gk; c.goal = g; }
  if (c.path.length) {
    const p = c.path[0], dx = p.x - c.x, dz = p.z - c.z, d = Math.hypot(dx, dz), sp = 1.55 * dt;
    if (d <= sp) { c.x = p.x; c.z = p.z; c.path.shift(); } else { c.x += dx / d * sp; c.z += dz / d * sp; }
    const ty = Math.atan2(dx, dz); c.yaw = angLerp(c.yaw, ty, 1 - Math.exp(-dt * 12)); c.pose = 'walk';
  } else { c.yaw = angLerp(c.yaw, g.yaw, 1 - Math.exp(-dt * 8)); c.pose = g.pose; }
  c.root.position.set(c.x, 0, c.z); c.root.rotation.y = c.yaw;
  applyPose(c, dt, t);
  // layar monitor sesuai aktivitas (hanya digambar ulang bila berubah; kode/iklan bergulir pelan)
  const dk = DESKS[a.name]; if (dk) { const want = c.goal && c.goal.key === 'desk' ? (c.act === 'idle' ? 'idle' : c.act) : 'idle';
    if (dk.screen.act !== want) drawScreen(dk.screen, want, 0);
    else if (['code', 'terminal', 'ads', 'think'].includes(want) && now - (dk.screen.last || 0) > .45) { dk.screen.last = now; dk.screen.phase++; drawScreen(dk.screen, want, dk.screen.phase); } }
}
const angLerp = (a, b, t) => { let d = ((b - a + Math.PI) % (Math.PI * 2) + Math.PI * 2) % (Math.PI * 2) - Math.PI; return a + d * t; };

/* ============================== Mochi si kucing ============================== */
const cat = (() => {
  const g = new THREE.Group(), o = mat('#e39b4b', { flat: true }), dk = mat('#b8692b'), wh = mat('#f6efe6');
  const body = mesh(capG(.12, .26, 8), o, 0, .25, 0, g); body.rotation.x = Math.PI / 2;
  [-.07, 0, .07].forEach(z => box(.2, .03, .04, dk, 0, .36, z, g, false));
  const head = new THREE.Group(); head.position.set(0, .36, .25); g.add(head); mesh(sphG(.11, 10, 8), o, 0, 0, 0, head); mesh(sphG(.05, 8, 6), wh, 0, -.03, .08, head, false);
  [-1, 1].forEach(s => { const e = mesh(G('ear', () => new THREE.ConeGeometry(.04, .08, 4)), o, s * .06, .1, -.01, head, false); e.rotation.z = -s * .2; mesh(sphG(.014, 6, 4), mat('#1b1b1b'), s * .04, .02, .1, head, false); });
  const legs = []; [[-.06, .13], [.06, .13], [-.06, -.13], [.06, -.13]].forEach(([x, z]) => { const l = new THREE.Group(); l.position.set(x, .18, z); g.add(l); mesh(cylG(.025, .025, .18, 6), o, 0, -.09, 0, l, false); legs.push(l); });
  const tail = new THREE.Group(); tail.position.set(0, .3, -.2); g.add(tail); const segs = []; let p = tail;
  for (let i = 0; i < 5; i++) { const s = new THREE.Group(); s.position.y = i ? .07 : 0; p.add(s); mesh(cylG(.022, .025, .08, 6), i % 2 ? dk : o, 0, .04, 0, s, false); segs.push(s); p = s; }
  tail.rotation.x = -.6; g.traverse(m => { if (m.isMesh) m.castShadow = true; }); dyn.add(g);
  return { g, head, legs, segs, x: 12, z: 8, yaw: 0, path: [], wait: 3, sit: 0, player: null };
})();
const catBusy = () => cat.player && byName[cat.player] && CH[cat.player] && CH[cat.player].idle.kind === 'cat';
function stepCat(dt, t) {
  if (cat.player && !catBusy()) cat.player = null;
  if (cat.player) cat.path = [];
  const playing = !!cat.player && CH[cat.player] && !CH[cat.player].path.length;
  if (!playing) { if (cat.path.length) { const p = cat.path[0], dx = p.x - cat.x, dz = p.z - cat.z, d = Math.hypot(dx, dz), sp = (cat.player ? .4 : .7) * dt;
      if (d <= sp) { cat.x = p.x; cat.z = p.z; cat.path.shift(); } else { cat.x += dx / d * sp; cat.z += dz / d * sp; } cat.yaw = angLerp(cat.yaw, Math.atan2(dx, dz), 1 - Math.exp(-dt * 6)); cat.sit = Math.max(0, cat.sit - dt * 3); }
    else if ((cat.wait -= dt) <= 0 && !cat.player) { const tgts = [[11, 7.4], [6, 7.4], [10, 15], [3.5, 14.4], [16, 13], [17, 4], [20.5, 3.3], [11, 1.6], [6.5, 14]];
      const [x, z] = tgts[Math.floor(Math.random() * tgts.length)]; cat.path = findPath(cat.x, cat.z, x + Math.random() - .5, z + Math.random() - .5); cat.wait = 6 + Math.random() * 10; }
    else cat.sit = Math.min(1, cat.sit + dt * 2); }
  else cat.sit = Math.min(1, cat.sit + dt * 2);
  const walking = cat.path.length && !playing; cat.g.position.set(cat.x, walking ? Math.abs(Math.sin(t * 12)) * .02 : 0, cat.z); cat.g.rotation.y = cat.yaw;
  cat.legs.forEach((l, i) => { l.rotation.x = walking ? Math.sin(t * 12 + (i % 2 ? 0 : Math.PI) + (i > 1 ? Math.PI : 0)) * .6 : (i > 1 ? -cat.sit * 1.2 : 0); });
  cat.g.children[0].rotation.x = Math.PI / 2 - cat.sit * .35; cat.head.rotation.y = Math.sin(t * .7) * .4; cat.head.rotation.x = playing ? Math.sin(t * 5) * .15 : 0;
  cat.segs.forEach((s, i) => s.rotation.z = Math.sin(t * (playing ? 6 : 2.2) + i * .6) * (playing ? .35 : .22));
}

/* ============================== kamera (putar 360°, zoom, geser) ============================== */
const CAM = { th: Math.PI * .25, ph: .56, r: 50, tx: W * .47, tz: D * .5 }, HOME = { ...CAM };
let camGoal = null;
function fitR() { const asp = stage.clientWidth / Math.max(1, stage.clientHeight); let lo = 10, hi = 160;
  for (let i = 0; i < 22; i++) { const r = (lo + hi) / 2; placeCam({ ...HOME, r }); let ok = true;
    for (const [x, y, z] of [[0, 0, 0], [W, 0, 0], [0, 0, D], [W, 0, D], [0, WALL_H, 0], [W, WALL_H, 0], [0, WALL_H, D]]) { const v = new THREE.Vector3(x, y, z).project(camera); if (Math.abs(v.x) > 1.04 || Math.abs(v.y) > .97) { ok = false; break; } }
    ok ? hi = r : lo = r; } return hi * (asp < .8 ? .62 : 1); }
function placeCam(c = CAM) { const cp = Math.cos(c.ph); camera.position.set(c.tx + c.r * cp * Math.sin(c.th), c.r * Math.sin(c.ph), c.tz + c.r * cp * Math.cos(c.th)); camera.lookAt(c.tx, .8, c.tz); camera.updateMatrixWorld(); }
function resize() { const w = stage.clientWidth, h = stage.clientHeight; if (!w || !h) return; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
  const was = HOME.r; HOME.r = fitR() * .86; if (!CAM.user || Math.abs(CAM.r - was) < .01) { CAM.r = HOME.r; } placeCam(); }
function setupInput() {
  const ptr = new Map(); let mode = '', last = null, pinch = 0, moved = 0;
  stage.addEventListener('contextmenu', e => e.preventDefault());
  stage.addEventListener('pointerdown', e => { if (e.target.closest('.hud')) return; stage.setPointerCapture(e.pointerId); ptr.set(e.pointerId, { x: e.clientX, y: e.clientY }); moved = 0;
    mode = (e.button === 2 || e.shiftKey) ? 'pan' : 'rot'; last = { x: e.clientX, y: e.clientY }; if (ptr.size === 2) { const [p, q] = [...ptr.values()]; pinch = Math.hypot(p.x - q.x, p.y - q.y); mode = 'pinch'; } stage.classList.add('drag'); camGoal = null; });
  stage.addEventListener('pointermove', e => {
    if (!ptr.has(e.pointerId)) { hoverAt(e); return; }
    ptr.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (mode === 'pinch' && ptr.size === 2) { const [p, q] = [...ptr.values()], d = Math.hypot(p.x - q.x, p.y - q.y); if (pinch) zoomBy(pinch / d); pinch = d;
      const mx = (p.x + q.x) / 2, my = (p.y + q.y) / 2; if (last && last.pinchMid) panBy(mx - last.x, my - last.y); last = { x: mx, y: my, pinchMid: true }; return; }
    const dx = e.clientX - last.x, dy = e.clientY - last.y; last = { x: e.clientX, y: e.clientY }; moved += Math.abs(dx) + Math.abs(dy);
    if (mode === 'rot') { CAM.th -= dx * .006; CAM.ph = Math.max(.28, Math.min(1.25, CAM.ph + dy * .004)); CAM.user = true; } else if (mode === 'pan') panBy(dx, dy); });

  const up = e => { ptr.delete(e.pointerId); if (!ptr.size) { stage.classList.remove('drag'); if (moved < 6 && e.type === 'pointerup') clickAt(e); mode = ''; } else { mode = 'rot'; const p = [...ptr.values()][0]; last = { x: p.x, y: p.y }; } pinch = 0; };
  stage.addEventListener('pointerup', up); stage.addEventListener('pointercancel', up);
  stage.addEventListener('wheel', e => { e.preventDefault(); camGoal = null; zoomBy(Math.exp(e.deltaY * .0012)); }, { passive: false });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      const drw = $('chat-drawer');
      if (drw && drw.classList.contains('open')) {
        closeDrawer();
        return;
      }
    }
    if (e.target.closest('input,textarea')) return;
    if (e.key === 'f' || e.key === 'F') toggleFull();
    if (e.key === 'Escape') select(null);
  });
}
function zoomBy(f) { CAM.r = Math.max(5, Math.min(HOME.r * 1.4, CAM.r * f)); CAM.user = true; }
function panBy(dx, dy) { followAgent = null; const k = CAM.r * .0008, c = Math.cos(CAM.th), s = Math.sin(CAM.th);
  CAM.tx = Math.max(-2, Math.min(W + 2, CAM.tx + (dx * c - dy * s * 1.2) * k)); CAM.tz = Math.max(-2, Math.min(D + 2, CAM.tz + (-dx * s - dy * c * 1.2) * k)); CAM.user = true; }
function resetCam() { camGoal = { ...HOME }; CAM.user = false; followAgent = null; }
function focusOn(name) { const c = CH[name]; if (!c) return; followAgent = name; camGoal = { th: CAM.th, ph: Math.max(.5, CAM.ph), r: Math.min(CAM.r, 13), tx: c.x, tz: c.z }; }
function toggleFull() { const host = $('stagewrap'); if (document.fullscreenElement) document.exitFullscreen(); else if (host.requestFullscreen) host.requestFullscreen().catch(() => {}); }
const ray = new THREE.Raycaster(), mv = new THREE.Vector2();
function pick(e) { const r = canvas.getBoundingClientRect(); mv.set((e.clientX - r.left) / r.width * 2 - 1, -(e.clientY - r.top) / r.height * 2 + 1); ray.setFromCamera(mv, camera);
  const h = ray.intersectObjects(HIT, false)[0]; return h ? h.object.userData.agent : null; }
function hoverAt(e) { const n = pick(e); if (n !== hovered) { hovered = n; stage.style.cursor = n ? 'pointer' : ''; } }
function clickAt(e) { const n = pick(e); select(n); if (n) focusOn(n); }

/* ============================== tampilan siang/malam ============================== */
let lightMode = (() => { try { return localStorage.getItem('office-light') || 'auto'; } catch (e) { return 'auto'; } })(), isNight = null;
function applyLight() {
  const night = lightMode === 'auto' ? (hourWIB() >= 18 || hourWIB() < 6) : lightMode === 'dark';
  document.querySelectorAll('[data-light]').forEach(b => b.classList.toggle('on', b.dataset.light === lightMode));
  $('modelabel').textContent = `${CFG.org || 'GoodCircle'} · Mode ${night ? 'gelap' : 'terang'} WIB`;
  if (night === isNight) return; isNight = night;
  scene.background = new THREE.Color(night ? '#141c33' : getComputedStyle(document.documentElement).getPropertyValue('--stagebg').trim() || '#eef2f6');
  hemi.intensity = night ? .45 : 1.6; hemi.color.set(night ? '#8fa2d6' : '#ffffff'); amb.intensity = night ? .12 : .35;
  sun.intensity = night ? .35 : 2.2; sun.color.set(night ? '#9fb3ff' : '#fff3e0');
  nightLights.forEach(l => l.intensity = night ? 9 : 0); lampShades.forEach(m => m.emissiveIntensity = night ? 1.2 : 0);
  windowMat.map = night ? cityNight : cityDay; windowMat.needsUpdate = true; renderer.toneMappingExposure = night ? 1.25 : 1.05;
}

/* ============================== papan & TV ============================== */
let wbDrawn = false, tvSig = '';
function drawWhiteboard() {
  if (!wbTex) return;
  const isImgReady = brandstoriaLogo && brandstoriaLogo.complete && brandstoriaLogo.naturalWidth > 0;
  if (wbDrawn === (isImgReady ? 'img' : 'fallback')) return;
  const { g } = wbTex.userData, w = 1024, h = 512;
  // Pure white background so the Brandstoria logo stands out with maximum contrast
  g.fillStyle = '#ffffff';
  g.fillRect(0, 0, w, h);
  if (isImgReady) {
    const imgW = brandstoriaLogo.naturalWidth, imgH = brandstoriaLogo.naturalHeight;
    const padX = 54, padY = 40;
    const maxW = w - padX * 2, maxH = h - padY * 2;
    const scale = Math.min(maxW / imgW, maxH / imgH);
    const drawW = imgW * scale, drawH = imgH * scale;
    const drawX = (w - drawW) / 2, drawY = (h - drawH) / 2;
    g.drawImage(brandstoriaLogo, drawX, drawY, drawW, drawH);
    wbDrawn = 'img';
  } else {
    g.fillStyle = '#1e293b';
    g.font = '700 48px system-ui, sans-serif';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillText('BRANDSTORIA', w / 2, h / 2);
    wbDrawn = 'fallback';
  }
  wbTex.needsUpdate = true;
}
let cbDrawn = false;
function drawCorkboard() {
  if (!cbTex) return;
  const isImgReady = digicornerLogo && digicornerLogo.complete && digicornerLogo.naturalWidth > 0;
  if (cbDrawn === (isImgReady ? 'img' : 'fallback')) return;
  const { g } = cbTex.userData, w = 1024, h = 512;
  // Pure white background so Digicorner logo stands out with maximum contrast
  g.fillStyle = '#ffffff';
  g.fillRect(0, 0, w, h);
  if (isImgReady) {
    const imgW = digicornerLogo.naturalWidth, imgH = digicornerLogo.naturalHeight;
    const padX = 54, padY = 40;
    const maxW = w - padX * 2, maxH = h - padY * 2;
    const scale = Math.min(maxW / imgW, maxH / imgH);
    const drawW = imgW * scale, drawH = imgH * scale;
    const drawX = (w - drawW) / 2, drawY = (h - drawH) / 2;
    g.drawImage(digicornerLogo, drawX, drawY, drawW, drawH);
    cbDrawn = 'img';
  } else {
    g.fillStyle = '#1e293b';
    g.font = '700 48px system-ui, sans-serif';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillText('DIGICORNER', w / 2, h / 2);
    cbDrawn = 'fallback';
  }
  cbTex.needsUpdate = true;
}
function drawTV(now) {
  if (!tvTex) return; const m = meeting.active; const sig = m ? 'm' + JSON.stringify(meeting.lines) + agents.map(a => a.name).join() : 'c' + wib(now) + (apiState ? apiState.actions + ':' + apiState.active : '');
  if (sig === tvSig) return; tvSig = sig; const { g } = tvTex.userData, w = 640, h = 360;
  const gr = g.createLinearGradient(0, 0, w, h); gr.addColorStop(0, '#0f2a5c'); gr.addColorStop(1, '#173a7a'); g.fillStyle = gr; g.fillRect(0, 0, w, h);
  if (m) { g.fillStyle = '#ffd54a'; g.font = '700 16px system-ui'; g.fillText('● RAPAT', 28, 36); g.fillStyle = '#fff'; g.font = '700 40px system-ui';
    g.fillText(meeting.kind === 'pagi' ? 'Rapat subuh' : 'Rapat malam', 28, 84); g.font = '15px system-ui'; g.fillStyle = 'rgba(255,255,255,.75)'; g.fillText(wib(now) + ' WIB · ' + agents.length + ' agen', 440, 36);
    let x = 28, y = 112; agents.forEach(a => { const t = short(a); g.font = '600 13px system-ui'; const tw = g.measureText(t).width + 18; if (x + tw > w - 20) { x = 28; y += 26; } if (y > 170) return;
      g.fillStyle = a.color || '#888'; roundRect(g, x, y, tw, 20, 10); g.fill(); g.fillStyle = '#fff'; g.fillText(t, x + 9, y + 14); x += tw + 6; });
    g.fillStyle = '#e6edff'; g.font = '16px system-ui'; (meeting.lines || []).slice(0, 6).forEach((l, i) => g.fillText(String(l).slice(0, 70), 28, 222 + i * 24));
  } else { g.fillStyle = 'rgba(255,255,255,.6)'; g.font = '600 15px system-ui'; g.fillText('HQ · LIVE', 28, 36); g.fillStyle = '#fff'; g.font = '700 84px system-ui'; g.fillText(wib(now), 28, 130);
    const S = apiState || {}; const tiles = [['Aksi', fmtNum(S.actions)], ['Token', fmtNum(((S.tokens || {}).in || 0) + ((S.tokens || {}).out || 0))], ['Kerja', (S.active || [0, 0]).join('/')], ['Tugas', (S.tasks || {}).total_open || 0]];
    tiles.forEach(([k, v], i) => { const x = 28 + i * 148; g.fillStyle = 'rgba(255,255,255,.1)'; roundRect(g, x, 180, 136, 120, 10); g.fill(); g.fillStyle = 'rgba(255,255,255,.65)'; g.font = '14px system-ui'; g.fillText(k, x + 14, 208); g.fillStyle = '#fff'; g.font = '700 34px system-ui'; g.fillText(String(v), x + 14, 262); }); }
  tvTex.needsUpdate = true;
}
function roundRect(g, x, y, w, h, r) { g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); }

/* ============================== overlay label ============================== */
const V3 = new THREE.Vector3();
function proj(x, y, z) { V3.set(x, y, z).project(camera); return { x: (V3.x * .5 + .5) * stage.clientWidth, y: (-V3.y * .5 + .5) * stage.clientHeight, vis: V3.z < 1 && Math.abs(V3.x) < 1.1 && Math.abs(V3.y) < 1.1 }; }
const DOMN = {};
let tip = null, tipUntil = 0;
function overlay(now) {
  const near = CAM.r < HOME.r * .55;
  LABELS.forEach(L => { if (!L.el) { L.el = el('div', 'zl ' + L.cls); const b = el('b', null, L.text); L.el.append(b); if (L.sub) L.el.append(el('small', null, L.sub)); if (L.color) L.el.style.setProperty('--c', L.color); ov.append(L.el); }
    const p = proj(L.x, L.y, L.z); L.el.style.display = p.vis ? '' : 'none'; L.el.style.transform = `translate(${p.x}px,${p.y}px) translate(-50%,-50%)`; });
  agents.forEach(a => { const c = CH[a.name]; if (!c) return; let d = DOMN[a.name];
    if (!d) { d = DOMN[a.name] = { nm: el('div', 'pill') }; d.nm.append(el('i'), el('b', null, short(a)), el('span')); d.nm.style.setProperty('--c', a.color || '#555'); ov.append(d.nm); }
    const on = selected === a.name || hovered === a.name, away = c.goal && c.goal.key !== 'desk';
    const show = on || near || a.role !== 'sub' || a.status !== 'idle' || (away && CAM.r < HOME.r * .8);
    const sitting = ['sit', 'type', 'mouse', 'think', 'phone', 'error', 'meet', 'sofa', 'beanbag', 'crouch'].includes(c.pose);
    const p = proj(c.x, sitting ? 1.62 : 2.02, c.z); d.nm.style.display = show && p.vis ? '' : 'none';
    if (show) { const lbl = c.label || ''; if (d.nm._l !== lbl) { d.nm.children[2].textContent = lbl; d.nm._l = lbl; }
      d.nm.classList.toggle('sel', on); d.nm.classList.toggle('warn', a.status === 'error' || a.status === 'waiting_approval'); d.nm.style.transform = `translate(${p.x}px,${p.y}px) translate(-50%,-100%)`; d.nm.style.zIndex = on ? 5 : (a.status !== 'idle' ? 3 : 1); }
    c.ring.visible = selected === a.name; });
  // tooltip aksi terbaru (gaya "▶ alat · detail")
  if (tip && now < tipUntil && CH[tip.agent]) { const c = CH[tip.agent], p = proj(c.x, 2.35, c.z); $('tip').style.display = p.vis ? '' : 'none'; $('tip').style.transform = `translate(${p.x}px,${p.y}px) translate(-50%,-100%)`; }
  else $('tip').style.display = 'none';
}
function showTip(agent, text) { tip = { agent }; $('tiptext').textContent = text; tipUntil = performance.now() / 1000 + 4.5; }

const TOTAL_DESK_SLOTS = 28;

function getSlotList() {
  const isOrchestrator = a => a.role === 'orchestrator' || a.division === 'komando';
  const DIGI_DIVS = ['data', 'infra', 'digicorner'];
  const BRAND_DIVS = ['strategi', 'funnel', 'distribusi', 'brandstoria'];

  const activeKomando = agents.filter(isOrchestrator);
  const activeDigi = agents.filter(a => !isOrchestrator(a) && DIGI_DIVS.includes(a.division));
  const activeBrand = agents.filter(a => !isOrchestrator(a) && (BRAND_DIVS.includes(a.division) || !DIGI_DIVS.includes(a.division)));

  const list = [];
  // 1. Ruang Komando (4 Desks)
  for (let i = 0; i < 4; i++) {
    if (activeKomando[i]) {
      list.push({ isSlot: false, ...activeKomando[i] });
    } else {
      const slotNum = String(i + 1).padStart(2, '0');
      list.push({
        isSlot: true,
        name: `slot_komando_${i + 1}`,
        alias: 'Slot Orchestrator',
        title: `Slot ${slotNum} — Komando Available`,
        role: 'available',
        division: 'komando',
        divLabel: `Komando · Desk ${i + 1}`,
        color: '#0284c7',
        status: 'available',
        text: 'Standby · Ready for orchestrator',
      });
    }
  }

  // 2. Digicorner (12 Desks)
  for (let i = 0; i < 12; i++) {
    if (activeDigi[i]) {
      list.push({ isSlot: false, ...activeDigi[i] });
    } else {
      const slotNum = String(i + 1).padStart(2, '0');
      list.push({
        isSlot: true,
        name: `slot_digi_${i + 1}`,
        alias: 'Slot Available',
        title: `Slot ${slotNum} — Digicorner Available`,
        role: 'available',
        division: 'digicorner',
        divLabel: `Digicorner · Desk ${i + 1}`,
        color: '#dc2626',
        status: 'available',
        text: 'Standby · Ready for agent',
      });
    }
  }

  // 3. Brandstoria (12 Desks)
  for (let i = 0; i < 12; i++) {
    if (activeBrand[i]) {
      list.push({ isSlot: false, ...activeBrand[i] });
    } else {
      const slotNum = String(i + 1).padStart(2, '0');
      list.push({
        isSlot: true,
        name: `slot_brand_${i + 1}`,
        alias: 'Slot Available',
        title: `Slot ${slotNum} — Brandstoria Available`,
        role: 'available',
        division: 'brandstoria',
        divLabel: `Brandstoria · Desk ${i + 1}`,
        color: '#ea580c',
        status: 'available',
        text: 'Standby · Ready for agent',
      });
    }
  }

  return list;
}

/* ============================== panel UI ============================== */
function initials(a) { return (short(a).replace(/[^A-Za-z]/g, '')[0] || '?').toUpperCase(); }
function avatar(a) {
  if (!a) {
    const s = el('span', 'av', '•');
    s.style.background = '#64748b';
    return s;
  }
  if (a.isSlot || a.status === 'available') {
    const s = el('span', 'av', '🪑');
    s.style.background = '#1e293b';
    s.style.color = '#94a3b8';
    s.style.border = '1px dashed #475569';
    return s;
  }
  const s = el('span', 'av', initials(a));
  s.style.background = a.color || '#2563eb';
  return s;
}
function renderChips() {
  const box_ = $('chips'); box_.innerHTML = '';
  const mk = (k, t) => { const b = el('button', 'chip' + (filter === k ? ' on' : ''), t); b.onclick = () => { filter = k; renderChips(); renderFeed(); }; box_.append(b); };
  mk('all', 'Semua');
  Object.entries(DIVS).forEach(([k, v]) => { mk(k, v.name.split(' ')[0]); });
}
const KIND_ICON = { user: '💬', tool: '▶', reply: '💬', handoff: '📨', task: '📥', approval: '✋', error: '⚠', meeting: '📋', watchdog: '🛟', case: '📁', task_list: '🗂', escalation: '⚠' };
function feedRow(f) {
  const isUser = f.kind === 'user';
  const a = byName[f.agent];
  const d = el('div', 'fi k-' + (f.kind || ''));
  if (isUser) {
    const u = el('span', 'av', '👤');
    u.style.background = '#2563eb';
    u.style.color = '#fff';
    d.append(u);
  } else {
    d.append(avatar(a));
  }
  const body = el('div', 'fb');
  const t = el('div', 'ft');
  t.textContent = (KIND_ICON[f.kind] || '•') + ' ' + (f.text || '');
  body.append(t);
  d.append(body);
  const tm = el('span', 'tm', ago(f.ts));
  tm.dataset.ts = f.ts;
  d.append(tm);
  return d;
}
function renderFeed() { const box_ = $('feed'); box_.innerHTML = ''; feed.filter(f => filter === 'all' || (byName[f.agent] || {}).division === filter).slice(-60).reverse().forEach(f => box_.append(feedRow(f))); }
function addFeed(f) {
  feed.push(f);
  if (feed.length > 300) feed.shift();
  if (filter === 'all' || (byName[f.agent] || {}).division === filter) {
    const box_ = $('feed');
    box_.prepend(feedRow(f));
    while (box_.children.length > 60) box_.lastChild.remove();
  }
  if (f.kind === 'user' && byName[f.agent]) {
    showTip(f.agent, (f.text || ''));
  } else if (f.kind === 'tool' && byName[f.agent]) {
    showTip(f.agent, '▶ ' + (f.text || ''));
  }
}
function badgeOf(a) {
  if (a.isSlot || a.status === 'available') return ['OPEN', 'idle'];
  if (a.status === 'error') return ['MACET', 'bad'];
  if (a.status === 'waiting_approval') return ['NUNGGU', 'warn'];
  if (['thinking', 'tool', 'delegating', 'chatting'].includes(a.status)) return ['KERJA', 'ok'];
  return ['SIAGA', 'idle'];
}
const CARDS = {};
function renderCards() {
  const box_ = $('cards');
  const list = getSlotList();
  const needsRebuild = !box_.children.length ||
    Object.keys(CARDS).length !== list.length ||
    list.some(a => !CARDS[a.name]);
  if (needsRebuild) {
    box_.innerHTML = '';
    for (const k in CARDS) delete CARDS[k];
    list.forEach(a => {
      const c = el('div', 'card ag' + (a.isSlot ? ' slot-available' : ''));
      c.onclick = () => {
        if (a.isSlot) {
          setMode('plan');
          const cmdIn = $('cmd-input');
          if (cmdIn) {
            cmdIn.placeholder = `Draft agent for ${a.divLabel}...`;
            cmdIn.focus();
          }
          return;
        }
        select(a.name);
        focusOn(a.name);
      };
      const top = el('div', 'agtop');
      top.append(avatar(a));
      const nm = el('div', 'agn');
      if (a.isSlot) {
        nm.append(el('b', null, a.title.split(' — ')[0]), el('small', null, a.divLabel));
      } else {
        nm.append(el('b', null, short(a)), el('small', null, roleLabel(a)));
      }
      top.append(nm, el('span', 'bd'));
      c.append(top, el('div', 'agline'), el('div', 'agmeta'));
      box_.append(c);
      CARDS[a.name] = c;
    });
  }
  list.forEach(a => {
    const c = CARDS[a.name];
    if (!c) return;
    const [t, cls] = badgeOf(a);
    const bd = c.querySelector('.bd');
    bd.textContent = t;
    bd.className = 'bd ' + cls;
    if (a.isSlot) {
      c.querySelector('.agline').textContent = '◦ Ready for agent';
      c.querySelector('.agmeta').textContent = 'Empty desk · Unassigned';
      c.classList.remove('sel');
    } else {
      const ch = CH[a.name];
      c.querySelector('.agline').textContent = (a.status === 'idle' ? '◦ ' + ((ch && ch.label) || 'siaga') : '▶ ' + (a.text || ''));
      const n = (apiState && apiState.agents && apiState.agents[a.name]) || {};
      c.querySelector('.agmeta').textContent = `${n.actions || 0} aksi · ${fmtNum((n.tin || 0) + (n.tout || 0))} tok · ${n.last ? ago(n.last) : '-'}`;
      c.classList.toggle('sel', selected === a.name);
    }
  });
}
function renderStats() {
  const S = apiState; if (!S) return;
  const list = agents.length ? agents : [];
  $('s-out').textContent = fmtNum(S.tokens.out); $('s-in').textContent = fmtNum(S.tokens.in); $('s-act').textContent = fmtNum(S.actions);
  const work = agents.filter(a => ['thinking', 'tool', 'delegating', 'chatting'].includes(a.status)).length;
  $('s-ses').textContent = `${work}/${list.length}`;
  $('s-meet').textContent = S.next_meeting && S.next_meeting.ts ? wib(S.next_meeting.ts) : '-'; $('s-meet-l').textContent = S.next_meeting ? S.next_meeting.name.toUpperCase() : 'RAPAT BERIKUTNYA';
  if (S.ram_free) $('s-ram').textContent = S.ram_free + ' free';
}
let tab = 'backlog';
function renderSide() { const S = apiState; if (!S) return; const T = S.tasks; $('n-backlog').textContent = T.total_open; $('n-cron').textContent = S.crons.length;
  document.querySelectorAll('.tab').forEach(b => b.classList.toggle('on', b.dataset.tab === tab)); const box_ = $('side'); box_.innerHTML = '';
  if (tab === 'backlog') { const today = new Date().toLocaleDateString('en-CA', { timeZone: CFG.tz || 'Asia/Jakarta' });
    const sec = (title, rows) => { const s = el('div', 'sec'); const h = el('div', 'sech'); h.append(el('b', null, title), el('span', 'cnt', String(rows.length))); s.append(h);
      if (!rows.length) s.append(el('div', 'mut', '—')); rows.forEach(t => { const r = el('label', 'task'); const cb = el('input'); cb.type = 'checkbox'; cb.disabled = !OWNER;
        cb.onchange = () => fetch(`/api/tasks/${t.id}/done`, { method: 'POST' }).then(() => setTimeout(poll, 300)); r.append(cb);
        const tt = el('span', 'tt', OWNER ? t.title : `Tugas #${t.id} · ${t.owner}`); if (t.due && t.due <= today) tt.classList.add('due'); r.append(tt); if (t.due) r.append(el('span', 'dt' + (t.due <= today ? ' due' : ''), t.due)); s.append(r); }); box_.append(s); };
    sec('Deadline dekat', T.deadline); sec('Nunggu owner', T.nunggu_owner); sec('Sedang jalan', T.jalan); sec('Ide / nanti', T.ide);
    if (!OWNER) box_.append(el('p', 'mut', 'Judul tugas hanya terlihat oleh pemilik.')); if (OWNER && S.drafts) { const p = el('p', 'mut'); const aa = el('a', null, `${S.drafts} usulan SOP menunggu persetujuan →`); aa.href = '/pengetahuan'; p.append(aa); box_.append(p); } }
  else { S.crons.forEach(c => { const r = el('div', 'cron'); r.append(el('b', null, c.name), el('span', 'mut', c.next ? nextLabel(c.next) : c.cron)); box_.append(r); }); } }
function nextLabel(ts) { const d = new Date(ts * 1000), n = new Date(); const opt = { timeZone: CFG.tz || 'Asia/Jakarta' }; const ds = d.toLocaleDateString('en-CA', opt), ns = n.toLocaleDateString('en-CA', opt);
  const tm = wib(ts); if (ds === ns) return 'Hari ini ' + tm; const tmr = new Date(n.getTime() + 864e5).toLocaleDateString('en-CA', opt); return (ds === tmr ? 'Besok ' : ds + ' ') + tm; }
function select(name) {
  selected = name;
  renderCards();
  const pnl = $('detail');
  if (!name || !byName[name] || byName[name].isSlot) { pnl.hidden = true; followAgent = null; return; }
  followAgent = name;
  const a = byName[name];
  pnl.hidden = false;
  pnl.innerHTML = '';
  const h = el('div', 'agtop');
  h.append(avatar(a));
  const nm = el('div', 'agn');
  nm.append(el('b', null, short(a)), el('small', null, a.title));
  h.append(nm);
  const x = el('button', 'x', '×');
  x.onclick = () => select(null);
  h.append(x);
  pnl.append(h);
  pnl.append(el('div', 'agline', (a.status === 'idle' ? (CH[name] && CH[name].label) || 'siaga' : a.text) || ''));
  const fl = el('div', 'dfeed');
  feed.filter(f => f.agent === name).slice(-6).reverse().forEach(f => fl.append(el('div', null, `${wib(f.ts)} ${f.text}`)));
  pnl.append(fl);

  const actRow = el('div', 'agtop');
  actRow.style.marginTop = '8px';
  actRow.style.gap = '8px';
  const chatBtn = el('button', 'hbtn', '💬 Chat in Drawer');
  chatBtn.style.padding = '4px 10px';
  chatBtn.onclick = () => openDrawer(name);
  actRow.append(chatBtn);
  if (OWNER) {
    const lk = el('a', null, 'Full Page →');
    lk.href = '/a/' + encodeURIComponent(name);
    lk.style.alignSelf = 'center';
    actRow.append(lk);
  }
  pnl.append(actRow);

  const sel = $('cmd-target');
  if (sel) sel.value = name;
  updateDrawerHeader(name);
}

/* ============================== Command Bar & Drawer ============================== */
let currentMode = 'plan';
let activeDrawerAgent = 'nata';
let isSendingChat = false;

function setMode(mode) {
  currentMode = mode === 'build' ? 'build' : 'plan';
  const planBtn = $('btn-mode-plan');
  const buildBtn = $('btn-mode-build');
  if (planBtn) planBtn.classList.toggle('on', currentMode === 'plan');
  if (buildBtn) buildBtn.classList.toggle('on', currentMode === 'build');

  const badge = $('drawer-mode-badge');
  if (badge) {
    badge.className = 'mc-mode-badge ' + currentMode;
    badge.textContent = currentMode === 'plan'
      ? 'Mode: PLAN (Discussion & Strategy)'
      : 'Mode: BUILD (Execution & Delegation)';
  }

  const cmdIn = $('cmd-input');
  if (cmdIn) {
    cmdIn.placeholder = currentMode === 'plan'
      ? 'Plan Mode: Discuss or refine tasks... (Press Enter)'
      : 'Build Mode: Assign task for immediate execution & delegation... (Press Enter)';
  }
  const drwIn = $('drawer-input');
  if (drwIn) {
    drwIn.placeholder = currentMode === 'plan'
      ? 'Type instructions in Plan Mode... (Enter to send, Shift+Enter for newline)'
      : 'Type instructions in Build Mode... (Enter to send, Shift+Enter for newline)';
  }
}

function populateTargetSelector(list) {
  const sel = $('cmd-target');
  if (!sel) return;
  const currentVal = sel.value;
  sel.innerHTML = '';

  const activeAgents = list || [];
  if (!activeAgents.length) {
    const opt = el('option', null, 'Office Standby (0 agents)');
    opt.value = '';
    sel.append(opt);
    return;
  }

  const orch = activeAgents.find(a => a.role === 'orchestrator' || a.name === 'nata') || activeAgents[0];
  if (orch) {
    const opt = el('option', null, `${short(orch)} (${roleLabel(orch) || 'Orchestrator'})`);
    opt.value = orch.name;
    sel.append(opt);
  }
  const others = activeAgents.filter(a => a.name !== (orch && orch.name)).sort((a, b) => (short(a) || '').localeCompare(short(b) || ''));
  others.forEach(a => {
    const role = roleLabel(a) || a.division || 'Agent';
    const opt = el('option', null, `${short(a)} (${role})`);
    opt.value = a.name;
    sel.append(opt);
  });
  if (activeAgents.some(a => a.name === currentVal)) {
    sel.value = currentVal;
  } else {
    sel.value = orch ? orch.name : '';
  }
}

function updateDrawerHeader(name) {
  activeDrawerAgent = name || (agents[0] && agents[0].name) || '';
  const a = byName[activeDrawerAgent];
  const av = $('drawer-avatar');
  const nm = $('drawer-agent-name');
  const rl = $('drawer-agent-role');
  if (!a || a.isSlot) {
    if (av) {
      av.textContent = '🪑';
      av.style.background = '#334155';
    }
    if (nm) nm.textContent = 'Office Standby';
    if (rl) rl.textContent = 'No agents active';
    return;
  }
  if (av) {
    av.textContent = initials(a);
    av.style.background = a.color || '#2563eb';
  }
  if (nm) nm.textContent = short(a);
  if (rl) rl.textContent = roleLabel(a) || a.division || 'Agent';
}

function openDrawer(name, skipHistory) {
  const drw = $('chat-drawer');
  if (!drw) return;
  if (name) {
    activeDrawerAgent = name;
    const sel = $('cmd-target');
    if (sel && sel.value !== name) sel.value = name;
  } else {
    const sel = $('cmd-target');
    activeDrawerAgent = (sel && sel.value) ? sel.value : ((agents[0] && agents[0].name) || '');
  }
  updateDrawerHeader(activeDrawerAgent);
  drw.classList.add('open');
  const dot = $('drawer-unread');
  if (dot) dot.style.display = 'none';
  if (!skipHistory && activeDrawerAgent && byName[activeDrawerAgent] && !byName[activeDrawerAgent].isSlot) {
    loadChatHistory(activeDrawerAgent);
  }
  const drwIn = $('drawer-input');
  if (drwIn) setTimeout(() => drwIn.focus(), 120);
}

function closeDrawer() {
  const drw = $('chat-drawer');
  if (drw) drw.classList.remove('open');
}

function toggleDrawer() {
  const drw = $('chat-drawer');
  if (drw && drw.classList.contains('open')) {
    closeDrawer();
  } else {
    openDrawer();
  }
}

function formatMessageHTML(raw) {
  if (!raw) return '';
  let s = String(raw)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');

  s = s.replace(/```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g, (match, lang, code) => {
    return `<pre><code>${code.trim()}</code></pre>`;
  });

  s = s.replace(/`([^`\n]+)`/g, '<code>$1</code>');
  s = s.replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>');

  s = s.replace(/((?:Task delegated to|Delegasi ke|\[Delegasi)[^\n<]+)/gi, '<div class="mc-delegation-notice">$1</div>');
  s = s.replace(/(\b(?:vault\/|agents\/|data\/|core\/|dashboard\/|tests\/)[a-zA-Z0-9_\-\.\/]+|[A-Za-z0-9_\-]+\.(?:md|py|json|yaml|yml|csv|txt)\b)/g, '<span class="mc-filepath">$1</span>');

  const parts = s.split(/(<pre>[\s\S]*?<\/pre>)/);
  for (let i = 0; i < parts.length; i += 2) {
    parts[i] = parts[i].replace(/\n/g, '<br>');
  }
  return parts.join('');
}

function loadChatHistory(name) {
  const log = $('drawer-log');
  if (!log || isSendingChat) return;
  fetch('/api/history/' + encodeURIComponent(name), { credentials: 'same-origin' })
    .then(r => r.ok ? r.json() : [])
    .then(items => {
      if (activeDrawerAgent !== name || isSendingChat) return;
      log.innerHTML = '';
      if (!items || !items.length) {
        log.innerHTML = '<div class="mc-chat-empty">No messages yet. Send a task to get started.</div>';
        return;
      }
      items.forEach(m => {
        if (m.role === 'delegation') {
          const srcName = (byName[m.agent] && byName[m.agent].title) ? byName[m.agent].title.split(' — ')[0] : (m.agent || 'ORCHESTRATOR').toUpperCase();
          const dstName = (byName[m.to] && byName[m.to].title) ? byName[m.to].title.split(' — ')[0] : (m.to || 'team').toUpperCase();
          const dBubble = el('div', 'mc-bubble delegation-live');
          dBubble.innerHTML = `<div class="mc-del-header">🔄 <b>${srcName}</b> delegated task to <b>${dstName}</b>:</div><div class="mc-del-body">${formatMessageHTML(m.content)}</div>`;
          log.append(dBubble);
        } else {
          const bubble = el('div', 'mc-bubble ' + (m.role === 'user' ? 'user' : 'assistant'));
          bubble.innerHTML = formatMessageHTML(m.content);
          log.append(bubble);
        }
      });
      log.scrollTop = log.scrollHeight;
    })
    .catch(() => {
      if (activeDrawerAgent === name && !isSendingChat) {
        log.innerHTML = '<div class="mc-chat-empty">Unable to load conversation history.</div>';
      }
    });
}

function sendChatMessage(agentName, text) {
  if (!text || isSendingChat) return;
  const target = agentName || activeDrawerAgent || 'nata';
  isSendingChat = true;

  const cmdSend = $('cmd-send');
  const drwSend = $('drawer-send-btn');
  if (cmdSend) cmdSend.disabled = true;
  if (drwSend) drwSend.disabled = true;

  // Open drawer without wiping chat history
  openDrawer(target, true);

  const log = $('drawer-log');
  if (log) {
    const emptyMsg = log.querySelector('.mc-chat-empty');
    if (emptyMsg) emptyMsg.remove();

    const uBubble = el('div', 'mc-bubble user');
    uBubble.innerHTML = formatMessageHTML(text);
    log.append(uBubble);

    const targetShort = short(byName[target]) || target.toUpperCase();
    const tBubble = el('div', 'mc-bubble thinking');
    tBubble.id = 'chat-thinking-bubble';
    tBubble.textContent = `${targetShort} is thinking...`;
    log.append(tBubble);

    log.scrollTop = log.scrollHeight;
  }

  const cmdIn = $('cmd-input');
  const drwIn = $('drawer-input');
  if (cmdIn) cmdIn.value = '';
  if (drwIn) drwIn.value = '';

  // Show floating speech bubble over agent in 3D scene
  if (byName[target]) {
    showTip(target, '💬 You: ' + text.slice(0, 50));
  }

  // Instant physical 3D action check
  const lowText = text.toLowerCase();
  if (lowText.includes('kucing') || lowText.includes('cat') || lowText.includes('mochi')) {
    forceAgentAction(target, 'cat', 90, '🐱 Main sama Mochi');
  } else if (lowText.includes('kopi') || lowText.includes('coffee') || lowText.includes('ngopi')) {
    forceAgentAction(target, 'coffee', 90, '☕ Ngopi di bar');
  } else if (lowText.includes('sofa') || lowText.includes('lounge') || lowText.includes('santai')) {
    forceAgentAction(target, 'sofa', 90, '🛋️ Santai di sofa');
  } else if (lowText.includes('bean bag') || lowText.includes('beanbag')) {
    forceAgentAction(target, 'beanbag', 90, '🛋️ Santai di bean bag');
  } else if (lowText.includes('jendela') || lowText.includes('window') || lowText.includes('pemandangan')) {
    forceAgentAction(target, 'window', 90, '🪟 Lihat pemandangan');
  } else if (lowText.includes('papan') || lowText.includes('board') || lowText.includes('kalender')) {
    forceAgentAction(target, 'board', 90, '📋 Cek papan tugas');
  } else if (lowText.includes('meja') || lowText.includes('desk') || lowText.includes('kerja') || lowText.includes('pos')) {
    forceAgentAction(target, 'desk', 90, '🪑 Siaga di meja');
  }

  fetch('/api/chat/' + encodeURIComponent(target), {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message: text, mode: currentMode })
  })
    .then(r => r.ok ? r.json() : r.json().then(j => Promise.reject(new Error(j.error || 'Server error'))))
    .then(res => {
      const think = $('chat-thinking-bubble');
      if (think) think.remove();

      if (log) {
        const aBubble = el('div', 'mc-bubble assistant');
        aBubble.innerHTML = formatMessageHTML(res.text || '(No response)');
        log.append(aBubble);
        log.scrollTop = log.scrollHeight;
      }
      setTimeout(poll, 400);
    })
    .catch(err => {
      const think = $('chat-thinking-bubble');
      if (think) think.remove();
      if (log) {
        const errBubble = el('div', 'mc-bubble assistant');
        errBubble.style.borderColor = '#ef4444';
        errBubble.innerHTML = `<b>Error:</b> ${err.message || 'Failed to communicate with agent'}`;
        log.append(errBubble);
        log.scrollTop = log.scrollHeight;
      }
    })
    .finally(() => {
      isSendingChat = false;
      if (cmdSend) cmdSend.disabled = false;
      if (drwSend) drwSend.disabled = false;
      if (drwIn) drwIn.focus();
    });
}

function setupCommandBar() {
  const planBtn = $('btn-mode-plan');
  const buildBtn = $('btn-mode-build');
  if (planBtn) planBtn.onclick = () => setMode('plan');
  if (buildBtn) buildBtn.onclick = () => setMode('build');

  const sel = $('cmd-target');
  if (sel) {
    sel.onchange = e => {
      activeDrawerAgent = e.target.value;
      updateDrawerHeader(activeDrawerAgent);
      const drw = $('chat-drawer');
      if (drw && drw.classList.contains('open')) {
        loadChatHistory(activeDrawerAgent);
      }
    };
  }

  const cmdSend = $('cmd-send');
  if (cmdSend) {
    cmdSend.onclick = () => {
      const txt = ($('cmd-input').value || '').trim();
      const tgt = ($('cmd-target').value || '').trim() || (agents[0] && agents[0].name) || '';
      if (!tgt) {
        alert('Belum ada agen aktif. Silakan buat atau tambahkan agen terlebih dahulu.');
        return;
      }
      sendChatMessage(tgt, txt);
    };
  }

  const cmdIn = $('cmd-input');
  if (cmdIn) {
    cmdIn.onkeydown = e => {
      if (e.key === 'Enter') {
        e.preventDefault();
        const txt = (cmdIn.value || '').trim();
        const tgt = ($('cmd-target').value || '').trim() || (agents[0] && agents[0].name) || '';
        if (!tgt) {
          alert('Belum ada agen aktif. Silakan buat atau tambahkan agen terlebih dahulu.');
          return;
        }
        sendChatMessage(tgt, txt);
      }
    };
  }

  const drwToggle = $('cmd-drawer-toggle');
  if (drwToggle) drwToggle.onclick = toggleDrawer;

  const drwClose = $('drawer-close-btn');
  if (drwClose) drwClose.onclick = closeDrawer;

  const drwSend = $('drawer-send-btn');
  if (drwSend) {
    drwSend.onclick = () => {
      const txt = ($('drawer-input').value || '').trim();
      if (!activeDrawerAgent || !byName[activeDrawerAgent] || byName[activeDrawerAgent].isSlot) {
        alert('Belum ada agen aktif.');
        return;
      }
      sendChatMessage(activeDrawerAgent, txt);
    };
  }

  const drwIn = $('drawer-input');
  if (drwIn) {
    drwIn.onkeydown = e => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        const txt = (drwIn.value || '').trim();
        if (!activeDrawerAgent || !byName[activeDrawerAgent] || byName[activeDrawerAgent].isSlot) {
          alert('Belum ada agen aktif.');
          return;
        }
        sendChatMessage(activeDrawerAgent, txt);
      }
    };
  }

  const resetBtn = $('drawer-reset-btn');
  if (resetBtn) {
    resetBtn.onclick = () => {
      if (!activeDrawerAgent || !byName[activeDrawerAgent] || byName[activeDrawerAgent].isSlot) return;
      if (!confirm(`Clear chat history with ${short(byName[activeDrawerAgent]) || activeDrawerAgent}?`)) return;
      fetch('/api/reset/' + encodeURIComponent(activeDrawerAgent), { method: 'POST', credentials: 'same-origin' })
        .then(() => loadChatHistory(activeDrawerAgent));
    };
  }
}

/* ============================== data ============================== */
function upsertAgents(list) {
  agents = list || [];
  byName = {};
  getSlotList().forEach(s => byName[s.name] = s);
  agents.forEach(a => byName[a.name] = a);
  if (!built) {
    buildDesks(agents);
    agents.forEach((a, i) => {
      const c = CH[a.name] = makeChar(a, i);
      HIT.push(c.hit);
      const dk = DESKS[a.name];
      if (dk) { c.x = dk.seat.x; c.z = dk.seat.z; }
    });
    renderChips();
  } else {
    agents.forEach((a, i) => {
      if (!CH[a.name]) {
        const c = CH[a.name] = makeChar(a, i);
        HIT.push(c.hit);
        const dk = DESKS[a.name];
        if (dk) { c.x = dk.seat.x; c.z = dk.seat.z; }
      }
    });
  }
  populateTargetSelector(agents);
}

function onEvent(ev) {
  if (ev.type === 'snapshot') {
    upsertAgents(ev.agents);
    feed = ev.feed || [];
    meeting = ev.meeting || { active: false };
    renderFeed();
    renderCards();
    renderStats();
    return;
  }
  if (ev.type === 'office_action') {
    forceAgentAction(ev.agent, ev.spot, ev.duration || 60, ev.text);
    return;
  }
  if (ev.type === 'status') {
    const a = byName[ev.agent];
    if (a) {
      Object.assign(a, { status: ev.status, text: ev.text, since: ev.since, to: ev.to, act: ev.act });
      renderCards();
      if (selected === ev.agent) select(ev.agent);
    }
    const think = $('chat-thinking-bubble');
    if (think && ev.agent === activeDrawerAgent && ['thinking', 'tool', 'delegating'].includes(ev.status)) {
      const agName = (byName[ev.agent] && byName[ev.agent].title) ? byName[ev.agent].title.split(' — ')[0] : ev.agent.toUpperCase();
      const statusDesc = ev.text || ev.public || (ev.status === 'thinking' ? 'thinking' : 'working');
      think.textContent = `${agName}: ${statusDesc}...`;
    }
    return;
  }
  if (ev.type === 'feed') {
    addFeed(ev);
    const log = $('drawer-log');
    if (log && ev.kind === 'handoff') {
      const srcName = (byName[ev.agent] && byName[ev.agent].title) ? byName[ev.agent].title.split(' — ')[0] : (ev.agent || 'ORCHESTRATOR').toUpperCase();
      const dstName = (byName[ev.to] && byName[ev.to].title) ? byName[ev.to].title.split(' — ')[0] : (ev.to ? ev.to.toUpperCase() : 'team member');
      const delMsg = ev.text || ev.private || ev.public || '';
      const dBubble = el('div', 'mc-bubble delegation-live');
      dBubble.innerHTML = `<div class="mc-del-header">🔄 <b>${srcName}</b> delegated task to <b>${dstName}</b>:</div><div class="mc-del-body">${formatMessageHTML(delMsg)}</div>`;
      const think = $('chat-thinking-bubble');
      if (think) {
        log.insertBefore(dBubble, think);
        think.textContent = `${dstName} is working on the task at their desk...`;
      } else {
        log.append(dBubble);
      }
      log.scrollTop = log.scrollHeight;
    } else if (log && ev.kind === 'tool') {
      const think = $('chat-thinking-bubble');
      if (think && ev.agent) {
        const agName = (byName[ev.agent] && byName[ev.agent].title) ? byName[ev.agent].title.split(' — ')[0] : ev.agent.toUpperCase();
        const actionDesc = ev.text || ev.public || ev.private || 'working on steps';
        think.textContent = `${agName} is working: ${actionDesc}...`;
      }
    } else if (log && ev.kind === 'reply') {
      const think = $('chat-thinking-bubble');
      if (think && ev.agent && ev.agent !== activeDrawerAgent) {
        const agName = (byName[ev.agent] && byName[ev.agent].title) ? byName[ev.agent].title.split(' — ')[0] : ev.agent.toUpperCase();
        const activeName = (byName[activeDrawerAgent] && byName[activeDrawerAgent].title) ? byName[activeDrawerAgent].title.split(' — ')[0] : activeDrawerAgent.toUpperCase();
        think.textContent = `${agName} finished work. ${activeName} is synthesizing deliverables...`;
      }
    }
    const drw = $('chat-drawer');
    if (drw && !drw.classList.contains('open')) {
      const dot = $('drawer-unread');
      if (dot) dot.style.display = '';
    }
    return;
  }
  if (ev.type === 'meeting') {
    meeting = { active: ev.active, kind: ev.kind, lines: ev.lines || [], until: ev.until };
    tvSig = '';
    return;
  }
}

function startData() {
  if (CFG.initial_agents && CFG.initial_agents.length > 0) {
    try {
      upsertAgents(CFG.initial_agents);
      renderCards();
      renderStats();
    } catch (e) { console.error(e); }
  }
  const url = '/office/stream' + (CFG.mode === 'viewer' ? '?v=' + encodeURIComponent(CFG.token) : '');
  let es, retry = 1000;
  const connect = () => {
    es = new EventSource(url);
    es.onopen = () => { $('live').textContent = 'LIVE'; $('live').className = 'live on'; retry = 1000; };
    es.onmessage = m => { try { onEvent(JSON.parse(m.data)); } catch (e) { console.error(e); } };
    es.onerror = () => { $('live').textContent = 'connecting…'; $('live').className = 'live'; es.close(); setTimeout(connect, retry); retry = Math.min(retry * 2, 15000); };
  };
  connect();
  poll();
  setInterval(poll, 15000);
  setInterval(() => {
    document.querySelectorAll('.tm[data-ts]').forEach(t => t.textContent = ago(+t.dataset.ts));
    $('s-wib').textContent = wib(Date.now() / 1000, true);
  }, 1000);
}

function poll() {
  const u = '/office/api/state' + (CFG.mode === 'viewer' ? '?v=' + encodeURIComponent(CFG.token) : '');
  fetch(u, { credentials: 'same-origin' })
    .then(r => r.ok ? r.json() : null)
    .then(j => {
      if (!j) return;
      apiState = j;
      renderStats();
      renderSide();
      renderCards();
      drawWhiteboard();
      drawCorkboard();
    })
    .catch(() => {});
}

/* ============================== loop ============================== */
const clock = new THREE.Clock();
let lastLight = 0;
function tick() {
  requestAnimationFrame(tick);
  const dt = Math.min(clock.getDelta(), .25), t = clock.elapsedTime, now = Date.now() / 1000;
  if (followAgent && CH[followAgent]) {
    const fc = CH[followAgent];
    if (camGoal) {
      camGoal.tx = fc.x;
      camGoal.tz = fc.z;
    } else {
      const k = 1 - Math.exp(-dt * 5);
      CAM.tx = lerp(CAM.tx, fc.x, k);
      CAM.tz = lerp(CAM.tz, fc.z, k);
    }
  }
  if (camGoal) {
    const k = 1 - Math.exp(-dt * 5);
    for (const key of ['th', 'ph', 'r', 'tx', 'tz']) CAM[key] = lerp(CAM[key], camGoal[key], k);
    if (Math.abs(CAM.r - camGoal.r) < .05 && Math.abs(CAM.tx - camGoal.tx) < .02) camGoal = null;
  }
  placeCam();
  walls.forEach(w => {
    const u = w.userData, cp = u.axis === 'x' ? camera.position.z : camera.position.x;
    w.visible = (cp - u.pos) * u.inward > 0;
  });
  if (built) {
    agents.forEach(a => {
      const c = CH[a.name];
      if (c) stepChar(c, a, dt, t, now);
    });
    stepCat(dt, t);
  }
  if (clockHands.length) {
    const d = new Date(new Date().toLocaleString('en-US', { timeZone: CFG.tz || 'Asia/Jakarta' }));
    clockHands[0].rotation.z = -((d.getHours() % 12) + d.getMinutes() / 60) / 12 * Math.PI * 2;
    clockHands[1].rotation.z = -d.getMinutes() / 60 * Math.PI * 2;
  }
  if (t - lastLight > 30 || isNight === null) {
    lastLight = t;
    applyLight();
  }
  drawTV(now);
  renderer.render(scene, camera);
  overlay(t);
}

/* ============================== mulai ============================== */
getSlotList().forEach(s => byName[s.name] = s);
renderCards();
renderChips();
populateTargetSelector(agents);
buildRoom();
document.querySelectorAll('[data-light]').forEach(b => b.onclick = () => {
  lightMode = b.dataset.light;
  try { localStorage.setItem('office-light', lightMode); } catch (e) {}
  isNight = null;
  applyLight();
});
$('home').onclick = resetCam;
$('full').onclick = toggleFull;
document.querySelectorAll('.tab').forEach(b => b.onclick = () => {
  tab = b.dataset.tab;
  renderSide();
});
new ResizeObserver(resize).observe(stage);
resize();
setupInput();
setupCommandBar();
setMode('plan');
applyLight();
startData();
tick();

window.__office = {
  agents: () => agents,
  ch: () => CH,
  ready: () => built,
  cam: CAM,
  home: HOME,
  select,
  focusOn,
  setLight: m => { lightMode = m; isNight = null; applyLight(); },
  meeting: () => meeting,
  simMeeting: on => { meeting = { active: !!on, kind: 'pagi', lines: ['(pratinjau)'] }; tvSig = ''; },
  setMode,
  openDrawer,
  closeDrawer,
  sendChatMessage
};
})();
