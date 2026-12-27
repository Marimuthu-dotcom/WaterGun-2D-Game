// Shared Socket.IO connection and player token.
const socket = io();

// sessionStorage is separate in each new tab and survives a refresh.
function getToken() {
  let token = sessionStorage.getItem("ww_token");
  if (!token) {
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    token = Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
    sessionStorage.setItem("ww_token", token);
  }
  return token;
}

// Draw the player list (used by the lobby and game pages).
function renderPlayers(players, myId) {
  const items = players.map(player => {
    const item = document.createElement("li");
    item.className = "flex justify-between gap-3 rounded-xl bg-sky-50 px-4 py-2";
    const name = document.createElement("span");
    const status = document.createElement("span");
    // textContent keeps names from being treated as HTML.
    name.textContent = player.name +
      (player.id === myId ? " (you)" : "") + (player.is_host ? " - Host" : "");
    status.textContent = player.connected ? "Connected" : "Reconnecting";
    item.append(name, status);
    return item;
  });
  document.getElementById("players").replaceChildren(...items);
}

function leaveRoom() {
  if (!socket.connected) { location.href = "/"; return; }
  socket.emit("leave_room", { token: getToken() }, () => { location.href = "/"; });
}

// Another page took over this player (for example, a duplicated tab).
socket.on("session_replaced", () => {
  socket.disconnect();  // a manual disconnect does not reconnect
  document.querySelector("dialog")?.close();
  document.getElementById("status")?.replaceChildren("Disconnected");
  document.getElementById("error").textContent =
    "This game is now open in another tab. Refresh to use this one.";
});

// The Back button can restore an old page with a dead connection.
addEventListener("pageshow", event => { if (event.persisted) location.reload(); });

// Short messages shown on the lobby and match pages.
function notify(message) {
  const notice = document.getElementById("notice");
  if (notice) notice.textContent = message;
}
socket.on("player_joined", data => notify(`${data.name} joined.`));
socket.on("player_left", data => notify(`${data.name} left.`));
socket.on("host_changed", data => notify(`${data.name} is now the host.`));
