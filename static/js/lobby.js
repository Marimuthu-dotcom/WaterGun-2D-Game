// Lobby page: live player list and the host's Start button.
const code = document.querySelector("main").dataset.code;
const statusText = document.getElementById("status");
const countText = document.getElementById("count");
const errorText = document.getElementById("error");
const hintText = document.getElementById("hint");
const startButton = document.getElementById("start-game");
let myId = null;
let latestRoom = null;

function show(room) {
  latestRoom = room;
  if (myId && room.status !== "waiting") {
    location.href = "/game/" + code;
    return;
  }
  countText.textContent = `Players: ${room.count} / ${room.max_players}`;
  renderPlayers(room.players, myId);
  const isHost = room.players.some(p => p.id === myId && p.is_host);
  const ready = room.count >= room.min_players && room.players.every(p => p.connected);
  startButton.classList.toggle("hidden", !isHost);
  startButton.disabled = !ready;
  if (ready) hintText.textContent = isHost ? "" : "Waiting for the host to start.";
  else hintText.textContent = "Need at least 2 players, all connected.";
}

// "connect" also fires after a dropped connection, so this rejoins automatically.
socket.on("connect", () => {
  socket.emit("join_room", { token: getToken(), code }, reply => {
    if (reply.ok) {
      errorText.textContent = "";
      statusText.textContent = "You are " + reply.you;
      myId = reply.your_id;
      show(reply.room);
    } else {
      errorText.textContent = reply.message;
      statusText.textContent = "";
      countText.textContent = "";
      hintText.textContent = "";
      startButton.classList.add("hidden");
      document.getElementById("players").replaceChildren();
    }
  });
});

socket.on("disconnect", () => {
  statusText.textContent = "Reconnecting...";
  startButton.disabled = true;
});
socket.on("lobby_updated", show);
socket.on("game_started", show);

startButton.onclick = () => {
  errorText.textContent = "";
  socket.emit("start_game", { token: getToken() }, reply => {
    if (!reply.ok) errorText.textContent = reply.message;
  });
};
document.getElementById("leave-room").onclick = leaveRoom;
