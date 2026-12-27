// Home page: create or join a room.
const nameInput = document.getElementById("name");
const codeInput = document.getElementById("code");
const errorText = document.getElementById("error");

function request(event, data) {
  // If still connecting, Socket.IO holds the event and sends it once connected.
  errorText.textContent = socket.connected ? "" : "Connecting to the server...";
  const payload = { token: getToken(), name: nameInput.value, ...data };
  socket.emit(event, payload, reply => {
    if (reply.ok) location.href = "/lobby/" + reply.room.code;
    else errorText.textContent = reply.message;
  });
}

function join() {
  const code = codeInput.value.trim().toUpperCase();
  if (code.length !== 5) {
    errorText.textContent = "Enter the 5-character room code.";
    return;
  }
  request("join_room", { code });
}

document.getElementById("create-room").onclick = () => request("create_room");
document.getElementById("join-room").onclick = () => {
  document.getElementById("join-box").classList.remove("hidden");
  codeInput.focus();
};
document.getElementById("join-submit").onclick = join;
codeInput.onkeydown = event => { if (event.key === "Enter") join(); };
