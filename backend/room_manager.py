"""In-memory rooms. No database: everything is lost when the server stops."""
import re
import secrets
import threading

from backend import game_manager as gm

MAX_PLAYERS = 4
MIN_PLAYERS = 2
CODE_LENGTH = 5
# No 0/O or 1/I, so codes are easy to read aloud.
CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class RoomError(Exception):
    """An error whose message is safe to show to the player."""


rooms = {}  # code -> {"host": token, "status": "waiting", "players": {token: player}}
lock = threading.RLock()


def valid_token(token):
    return isinstance(token, str) and re.fullmatch(r"[a-f0-9]{32}", token) is not None


def clean_name(name):
    if not isinstance(name, str):
        return ""
    return re.sub(r"[^A-Za-z0-9 _-]", "", name).strip()[:16]


def find_room_code(token):
    for code, room in rooms.items():
        if token in room["players"]:
            return code
    return None


def _default_name(room):
    used = {p["name"] for p in room["players"].values()}
    number = 1
    while f"Player {number}" in used:
        number += 1
    return f"Player {number}"


def _new_player(name, sid):
    # "version" counts connections, so an old cleanup timer can be ignored.
    # "id" is public; the token stays secret.
    return {"id": secrets.token_hex(4), "name": name, "sid": sid, "connected": True, "version": 0}


def create_room(token, name, sid):
    code = None
    while code is None or code in rooms:
        code = "".join(secrets.choice(CODE_CHARS) for _ in range(CODE_LENGTH))
    rooms[code] = {"host": token, "status": "waiting", "players": {}}
    rooms[code]["players"][token] = _new_player(clean_name(name) or "Player 1", sid)
    return code


def check_joinable(code, token):
    """Return the room if this token may enter it, otherwise raise RoomError."""
    room = rooms.get(code)
    if room is None:
        raise RoomError("Room not found. Check the code.")
    if token not in room["players"]:
        if room["status"] != "waiting":
            raise RoomError("That match has already started.")
        if len(room["players"]) >= MAX_PLAYERS:
            raise RoomError("That room is full.")
    return room


def join_room(code, token, name, sid):
    """Add a new player, or reconnect an existing one. Returns True if new."""
    room = check_joinable(code, token)
    player = room["players"].get(token)
    if player:
        player.update(sid=sid, connected=True, version=player["version"] + 1)
        return False
    room["players"][token] = _new_player(clean_name(name) or _default_name(room), sid)
    return True


def remove_player(code, token):
    """Remove a player. Returns (removed_player, new_host_name_or_None)."""
    room = rooms.get(code)
    if room is None or token not in room["players"]:
        return None, None
    player = room["players"].pop(token)
    if not room["players"]:
        del rooms[code]
        return player, None
    if room["host"] != token:
        return player, None
    # Prefer a connected player as the new host.
    new_host = max(room["players"], key=lambda t: room["players"][t]["connected"])
    room["host"] = new_host
    return player, room["players"][new_host]["name"]


def start_game(code, token, sid):
    """Start the match if this connection is the host and everyone is ready."""
    room = rooms.get(code)
    if room is None or token not in room["players"] or room["players"][token]["sid"] != sid:
        raise RoomError("You are not in this room.")
    if room["host"] != token:
        raise RoomError("Only the host can start the game.")
    if room["status"] != "waiting":
        raise RoomError("The game has already started.")
    if len(room["players"]) < MIN_PLAYERS:
        raise RoomError("At least 2 players are needed.")
    if not all(p["connected"] for p in room["players"].values()):
        raise RoomError("Wait for everyone to reconnect.")
    gm.spawn_players(room["players"])
    room["shots"] = []
    room["status"] = "playing"
    room["match"] = room.get("match", 0) + 1


def play_again(code, token, sid):
    """The host sends a finished room back to the lobby."""
    room = rooms.get(code)
    if room is None or token not in room["players"] or room["players"][token]["sid"] != sid:
        raise RoomError("You are not in this room.")
    if room["host"] != token:
        raise RoomError("Only the host can restart.")
    if room["status"] != "finished":
        raise RoomError("The match is not over yet.")
    room.update(status="waiting", result=None, shots=[])


def snapshot(code):
    """Room data that is safe to send to browsers (tokens are never included)."""
    room = rooms[code]
    return {
        "code": code,
        "status": room["status"],
        "result": room.get("result"),
        "max_players": MAX_PLAYERS,
        "host_name": room["players"][room["host"]]["name"],
        "count": len(room["players"]),
        "min_players": MIN_PLAYERS,
        "players": [
            {"id": p["id"], "name": p["name"], "connected": p["connected"],
             "is_host": t == room["host"]}
            for t, p in room["players"].items()
        ],
    }
