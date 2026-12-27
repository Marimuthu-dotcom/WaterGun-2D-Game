// Isometric renderer. Drawing only: the server still works in flat world coordinates.
const arena = document.getElementById("arena").getContext("2d");
const mini = document.getElementById("minimap").getContext("2d");
const K = 0.58;
const iso = (x, y, z = 0) => [480 + (x - y - 160) * K, 340 + (x + y - 800) * K / 2 - z];
const LOOKS = {  // shirt colour -> hair, gun colour
  "#f97316": ["#3b2314", "#22d3ee"], "#0284c7": ["#111827", "#facc15"],
  "#16a34a": ["#7c2d12", "#f472b6"], "#9333ea": ["#1f2937", "#a3e635"]
};
const anim = {};   // per-player animation memory
let scene = [], labels = [], currentMap = null;

function poly(points, fill, stroke) {
  arena.beginPath();
  points.forEach((p, i) => i ? arena.lineTo(...p) : arena.moveTo(...p));
  arena.closePath();
  arena.fillStyle = fill; arena.fill();
  if (stroke) { arena.strokeStyle = stroke; arena.lineWidth = 1; arena.stroke(); }
}
function oval(x, y, rx, ry, fill, line = "#1e293b") {
  arena.beginPath(); arena.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2);
  arena.fillStyle = fill; arena.fill();
  if (line) { arena.strokeStyle = line; arena.lineWidth = 1.2; arena.stroke(); }
}
function limb(points, width, color) {
  arena.lineCap = arena.lineJoin = "round";
  [["#1e293b", width + 2], [color, width]].forEach(([c, w]) => {
    arena.strokeStyle = c; arena.lineWidth = w; arena.beginPath();
    points.forEach((p, i) => i ? arena.lineTo(...p) : arena.moveTo(...p));
    arena.stroke();
  });
}
function box(x, y, w, d, h) {
  poly([iso(x, y + d), iso(x + w, y + d), iso(x + w, y + d, h), iso(x, y + d, h)], "#0e7490");
  poly([iso(x + w, y), iso(x + w, y + d), iso(x + w, y + d, h), iso(x + w, y, h)], "#155e75");
  poly([iso(x, y, h), iso(x + w, y, h), iso(x + w, y + d, h), iso(x, y + d, h)], "#67e8f9");
}

// Toy water blaster, drawn pointing right from the grip.
function blaster(color) {
  arena.strokeStyle = "#1e293b"; arena.lineWidth = 1.2;
  const part = (x, y, w, h, fill, r = 2) => {
    arena.beginPath(); arena.roundRect(x, y, w, h, r);
    arena.fillStyle = fill; arena.fill(); arena.stroke();
  };
  part(-2, 0, 5, 9, "#f97316");                 // handle
  part(5, 2, 2, 4, "#1e293b", 1);               // trigger
  part(-6, -6, 21, 8, color, 3);                // body
  part(15, -4, 7, 4, "#e2e8f0", 1);             // barrel
  part(22, -5, 3, 6, "#f97316", 1);             // nozzle
  oval(2, -10, 7, 5, "rgba(125,211,252,.9)");   // water tank
  oval(0, -12, 2, 1.5, "#fff", null);           // highlight
}

function character(p, a, now) {
  const [hair, gunColor] = LOOKS[p.color];
  const sx = p.fx - p.fy, sy = (p.fx + p.fy) / 2;
  const front = sy >= -0.01, side = sx < -0.01 ? -1 : 1;
  const moving = now - a.moved < 120;
  const step = moving ? Math.sin(now / 75) : 0;
  const bob = moving ? Math.abs(step) * 2.5 : Math.sin(now / 450);
  const hurt = now - a.hit < 300, firing = now - a.shot < 140;
  const dead = p.alive ? 0 : Math.min(1, (now - a.died) / 800);
  if (dead === 1) return;
  const [x, y] = iso(p.x, p.y);
  oval(x, y, 15, 7, "rgba(15,23,42,.25)", null);
  arena.save();
  arena.translate(x + (hurt ? Math.sin(now / 20) * 3 : 0), y);
  arena.rotate(-dead * Math.PI / 2 * side);
  arena.globalAlpha = (1 - dead) * (p.connected ? 1 : 0.45);

  [-1, 1].forEach(leg => {
    const swing = step * leg * 7;
    const foot = [leg * 5 + swing * side * 0.6, -3 - Math.max(0, swing * 0.5)];
    limb([[leg * 4, -22], [leg * 5 + swing * 0.3, -12], foot], 6, "#334155");
    oval(foot[0] + side * 2, foot[1] + 1, 5, 3, "#f8fafc");
  });
  arena.translate(0, -bob);
  const aim = Math.atan2(sy, sx), recoil = firing ? 3 : 0;
  const hand = [Math.cos(aim) * (12 - recoil), -31 + Math.sin(aim) * (8 - recoil)];
  const arms = () => {
    [-1, 1].forEach(s => {
      const end = s === side ? hand : [hand[0] + Math.cos(aim) * 8, hand[1] + Math.sin(aim) * 8];
      limb([[s * 9, -37], [(s * 11 + end[0]) / 2, -28], end], 4.5, "#e8b089");
      limb([[s * 9, -37], [s * 10, -33]], 6, p.color);
    });
    arena.save();
    arena.translate(...hand); arena.rotate(aim);
    if (sx < 0) arena.scale(1, -1);
    blaster(gunColor);
    if (firing) [0, 1, 2].forEach(i => oval(28 + i * 3, -2 + (i - 1) * 4, 2, 2, "#7dd3fc", null));
    arena.restore();
    oval(...hand, 3, 3, "#e8b089");
  };
  if (!front) arms();
  poly([[-10, -39], [10, -39], [8, -21], [-8, -21]], hurt ? "#ef4444" : p.color, "#1e293b");
  poly([[side * 3, -39], [side * 10, -39], [side * 8, -21], [side * 3, -21]], "rgba(0,0,0,.18)");
  arena.fillStyle = "#1e293b"; arena.fillRect(-8, -23, 16, 3);       // belt
  arena.fillStyle = "#e8b089"; arena.fillRect(-3, -43, 6, 5);        // neck
  oval(0, -50, 9, 10, "#f2c29b");
  if (front) {
    [-3, 4].forEach(e => {
      oval(e + side * 2, -50, 2, 2.3, "#fff", null);
      oval(e + side * 2.6, -50, 1.1, 1.4, "#1e293b", null);
    });
    limb([[side * 2 - 2, -45], [side * 2 + 2, -45]], 0.6, "#9f1239");
  }
  oval(0, front ? -56 : -51, 10, front ? 5.5 : 10, hair);            // hair
  if (front) arms();
  arena.restore();
}

function drawArena(map, players, myId) {
  const now = performance.now();
  currentMap = map; scene = []; labels = [];
  arena.fillStyle = "#082f49"; arena.fillRect(0, 0, 960, 640);
  const tints = ["#bae6fd", "#99f6e4", "#fde68a", "#fed7aa"];
  for (let x = 0; x < map.width; x += 40)
    for (let y = 0; y < map.height; y += 40) {
      const area = (x >= 480 ? 1 : 0) + (y >= 320 ? 2 : 0);
      poly([iso(x, y), iso(x + 40, y), iso(x + 40, y + 40), iso(x, y + 40)],
        tints[area], "rgba(255,255,255,.8)");
      if ((x + y) % 80) poly([iso(x + 12, y + 20), iso(x + 20, y + 12), iso(x + 28, y + 20),
        iso(x + 20, y + 28)], "rgba(255,255,255,.45)");
    }
  const me = players.find(p => p.id === myId);
  map.heal_spots.forEach(([x, y]) => {
    const [px, py] = iso(x, y), r = map.heal_radius * K;
    oval(px, py, r * 1.41, r * 0.71, me && me.heal_wait ? "#cbd5e1" : "#4ade80", "#14532d");
    arena.fillStyle = "#fff";
    arena.fillRect(px - 2, py - 7, 4, 14); arena.fillRect(px - 9, py - 2, 18, 4);
  });
  // Walls are cut into small blocks so characters sort correctly around them.
  map.walls.forEach(([x, y, w, d]) => {
    const front = y >= 620 || x >= 940;      // near walls stay low
    const h = front ? 8 : (w === 16 || d === 16) ? 34 : 24;
    const nx = Math.ceil(w / 24), ny = Math.ceil(d / 24);
    for (let i = 0; i < nx; i++)
      for (let j = 0; j < ny; j++) {
        const bx = x + i * w / nx, by = y + j * d / ny;
        scene.push([bx + by + w / nx / 2 + d / ny / 2, () => box(bx, by, w / nx, d / ny, h)]);
      }
  });
  players.forEach(p => {
    const a = anim[p.id] ||= { x: p.x, y: p.y, hp: p.hp, alive: p.alive, moved: 0, hit: 0, shot: 0, died: 0 };
    if (Math.hypot(p.x - a.x, p.y - a.y) > 0.3) a.moved = now;
    if (p.hp < a.hp) a.hit = now;
    if (a.alive && !p.alive) a.died = now;
    Object.assign(a, { x: p.x, y: p.y, hp: p.hp, alive: p.alive });
    scene.push([p.x + p.y, () => character(p, a, now)]);
    if (p.alive) labels.push([p, myId]);
  });
  drawMini(map, players, myId);
}

let lastShots = [];
function drawWater(shots, splashes) {
  const now = performance.now();
  shots.forEach(s => {
    // Direction comes from the previous frame, so the server payload is unchanged.
    const old = lastShots.find(o => Math.hypot(o.x - s.x, o.y - s.y) < 20);
    s.dx = old ? (s.x - old.x || old.dx || 0) : 0;
    s.dy = old ? (s.y - old.y || old.dy || 0) : 0;
    Object.entries(anim).forEach(([, a]) => {
      if (!old && Math.hypot(a.x - s.x, a.y - s.y) < 22) a.shot = now;
    });
    scene.push([s.x + s.y, () => {
      const len = Math.hypot(s.dx, s.dy) || 1;
      for (let i = 3; i >= 0; i--)
        oval(...iso(s.x - s.dx / len * i * 8, s.y - s.dy / len * i * 8, 31),
          5 - i, 5 - i, i ? "rgba(56,189,248,.6)" : "#0284c7", null);
      oval(...iso(s.x, s.y), 4, 2, "rgba(15,23,42,.2)", null);
    }]);
  });
  lastShots = shots;
  splashes.forEach(s => scene.push([s.x + s.y + 16, () => {
    const t = (now - s.start) / 250, [x, y] = iso(s.x, s.y, 28);
    for (let i = 0; i < 7; i++) {
      const angle = i * 0.9, r = 4 + t * (s.hit ? 24 : 14);
      oval(x + Math.cos(angle) * r, y + Math.sin(angle) * r * 0.6 + t * t * 10,
        3 * (1 - t) + 0.5, 3 * (1 - t) + 0.5, "#38bdf8", null);
    }
  }]));
  scene.sort((a, b) => a[0] - b[0]).forEach(item => item[1]());

  labels.forEach(([p, myId]) => {
    const [x, y] = iso(p.x, p.y);
    arena.fillStyle = "#0f172a"; arena.fillRect(x - 23, y - 71, 46, 7);
    arena.fillStyle = p.hp > 60 ? "#22c55e" : "#ef4444";
    arena.fillRect(x - 22, y - 70, 44 * p.hp / currentMap.max_hp, 5);
    arena.font = "bold 13px Roboto, Arial"; arena.textAlign = "center";
    arena.lineWidth = 3; arena.strokeStyle = "#fff";
    const name = p.name + (p.id === myId ? " (you)" : "");
    arena.strokeText(name, x, y - 75);
    arena.fillStyle = "#0f172a"; arena.fillText(name, x, y - 75);
  });
}

// The mini-map stays top-down.
function drawMini(map, players, myId) {
  const scale = mini.canvas.width / map.width;
  mini.fillStyle = "#e0f2fe"; mini.fillRect(0, 0, mini.canvas.width, mini.canvas.height);
  mini.fillStyle = "#075985";
  map.walls.forEach(wall => mini.fillRect(...wall.map(v => v * scale)));
  players.filter(p => p.alive).forEach(p => {
    mini.fillStyle = p.color; mini.beginPath();
    mini.arc(p.x * scale, p.y * scale, p.id === myId ? 5 : 3, 0, Math.PI * 2); mini.fill();
  });
}

function drawHeals(heals, players) {
  heals.forEach(heal => {
    const p = players.find(player => player.id === heal.id);
    if (!p) return;
    arena.font = "bold 18px Roboto, Arial"; arena.fillStyle = "#15803d";
    arena.fillText("+" + heal.amount, ...iso(p.x, p.y, -18));
  });
}
