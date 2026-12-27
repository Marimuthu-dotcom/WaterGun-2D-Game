// Match page: keyboard input, server state and the drawing loop.
// The browser sends only a direction. The server decides where you are.
const code = document.querySelector("main").dataset.code;
const statusText = document.getElementById("status");
const errorText = document.getElementById("error");
let myId = null;
let map = null;
let players = [];          // what is drawn
let target = [];           // latest positions from the server
let shots = [];
let heals = [];
let over = false;          // true once the result is shown
const resultBox = document.getElementById("result");
let splashes = [];         // short effects where drops land
const held = new Set();    // movement keys currently pressed

const KEYS = {
  KeyW: [0, -1], ArrowUp: [0, -1], KeyS: [0, 1], ArrowDown: [0, 1],
  KeyA: [-1, 0], ArrowLeft: [-1, 0], KeyD: [1, 0], ArrowRight: [1, 0]
};

function sendInput() {
  let dx = 0, dy = 0;
  held.forEach(key => { dx += KEYS[key][0]; dy += KEYS[key][1]; });
  if (socket.connected && myId) {
    socket.emit("player_move",
      { token: getToken(), dx: Math.sign(dx + dy), dy: Math.sign(dy - dx) });
  }
}

// Holding Space asks to fire repeatedly; the server enforces the cooldown.
let firing = null;

function shoot() {
  if (socket.connected && map && !over) socket.emit("player_shoot", { token: getToken() });
}

function stopFiring() {
  clearInterval(firing);
  firing = null;
}

addEventListener("keyup", event => {
  if (event.code === "Space" && !over) { event.preventDefault(); stopFiring(); }
});

addEventListener("keydown", event => {
  if (over) return;  // let the keyboard use the result buttons
  if (event.code === "Space") {
    event.preventDefault();
    if (!firing) { shoot(); firing = setInterval(shoot, 100); }
    return;
  }
  if (!KEYS[event.code]) return;
  event.preventDefault();  // stop arrow keys scrolling the page
  if (!held.has(event.code)) { held.add(event.code); sendInput(); }
});
addEventListener("keyup", event => {
  if (held.delete(event.code)) sendInput();
});
// A key released in another window is never reported, so stop on blur.
addEventListener("blur", () => { held.clear(); stopFiring(); sendInput(); });

function draw() {
  if (map) {
    players = target.map(next => {
      const old = players.find(p => p.id === next.id) || next;
      // Glide toward the server position to hide network jitter.
      return { ...next, x: old.x + (next.x - old.x) * 0.4, y: old.y + (next.y - old.y) * 0.4 };
    });
    drawArena(map, players, myId);
    splashes = splashes.filter(s => performance.now() - s.start < 250);
    drawWater(shots, splashes);
    heals = heals.filter(h => performance.now() - h.start < 900);
    drawHeals(heals, players);
    showHealth();
  }
  requestAnimationFrame(draw);
}

function showHealth() {
  const me = target.find(p => p.id === myId);
  const alive = target.filter(p => p.alive).length;
  statusText.textContent = `Players alive: ${alive} / ${target.length}`;
  if (!me) return;
  document.getElementById("hp").value = me.hp;
  document.getElementById("hp-text").textContent =
    me.alive ? `${me.hp} / ${map.max_hp}` : "Eliminated - you are watching";
}

socket.on("player_damaged", data => {
  if (data.id === myId) notify("You were hit!");
});
socket.on("player_healed", data => {
  heals.push({ ...data, start: performance.now() });
  if (data.id === myId) notify(`Healed ${data.amount} HP. Next heal in 10 seconds.`);
});
socket.on("player_eliminated", data => {
  notify(data.id === myId ? "You were eliminated." : `${data.name} was eliminated.`);
});

function showResult(room) {
  over = true;
  held.clear();
  stopFiring();
  const { winner, winner_id } = room.result;
  document.getElementById("result-title").textContent =
    !winner ? "It's a draw!" : winner_id === myId ? "You win!" : `${winner} wins!`;
  const isHost = room.players.some(p => p.id === myId && p.is_host);
  document.getElementById("play-again").classList.toggle("hidden", !isHost);
  document.getElementById("result-hint").textContent =
    isHost ? "" : "Waiting for the host to choose Play Again.";
  if (!resultBox.open) resultBox.showModal();
}

// Esc must not hide the result. Chrome can close a dialog on a second press.
resultBox.addEventListener("cancel", event => event.preventDefault());
resultBox.addEventListener("close", () => {
  if (over && socket.connected) resultBox.showModal();
});
document.getElementById("play-again").onclick = () => {
  socket.emit("play_again", { token: getToken() }, reply => {
    if (!reply.ok) document.getElementById("result-hint").textContent = reply.message;
  });
};
document.getElementById("go-home").onclick = leaveRoom;
socket.on("game_over", room => { if (myId) showResult(room); });

function toLobby() { location.href = "/lobby/" + code; }

socket.on("connect", () => {
  socket.emit("join_room", { token: getToken(), code }, reply => {
    if (!reply.ok) {
      // For example, the server restarted. Show the message, not an old result.
      over = false;
      resultBox.close();
      errorText.textContent = reply.message + " Use Leave Room to go home.";
      statusText.textContent = "";
      return;
    }
    if (reply.room.status === "waiting") return toLobby();
    errorText.textContent = "";
    myId = reply.your_id;
    socket.emit("request_game_state", { token: getToken() }, game => {
      if (!game.ok) return;
      map = game.map;
      target = game.state.players;
      sendInput();
      if (reply.room.status === "finished") showResult(reply.room);
    });
  });
});

socket.on("game_state_updated", state => {
  target = state.players;
  shots = state.shots;
  state.splashes.forEach(s => splashes.push({ ...s, start: performance.now() }));
});
socket.on("lobby_updated", room => {
  if (!myId) return;
  if (room.status === "waiting") toLobby();
  if (room.status === "finished") showResult(room);  // the host may have changed
});
socket.on("disconnect", () => { map = null; statusText.textContent = "Reconnecting..."; });
document.getElementById("leave-room").onclick = leaveRoom;
requestAnimationFrame(draw);
