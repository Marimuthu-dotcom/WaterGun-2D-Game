"""Socket.IO event handlers for rooms, match start, movement and shooting."""
import time

from flask import request
from flask_socketio import emit, join_room, leave_room

from backend import game_manager as gm
from backend import room_manager as rm

GRACE_SECONDS = 10  # time allowed to reconnect after a page change or refresh


def register_events(socketio):
    def broadcast_lobby(code):
        if code in rm.rooms:
            socketio.emit("lobby_updated", rm.snapshot(code), to=code)

    def game_loop(code, match):
        """Move players and send positions until this match ends."""
        last = time.monotonic()
        while True:
            socketio.sleep(gm.TICK)
            now = time.monotonic()
            seconds, last = min(now - last, 0.1), now
            with rm.lock:
                room = rm.rooms.get(code)
                if not room or room["status"] != "playing" or room["match"] != match:
                    return
                for player in room["players"].values():
                    gm.move(player, seconds)
                room["shots"], splashes = gm.update_shots(
                    room["shots"], room["players"], seconds)
                events = gm.apply_hits(splashes, room["players"])
                events += gm.apply_healing(room["players"], now)
                for name, payload in events:
                    socketio.emit(name, payload, to=code)
                socketio.emit("game_state_updated",
                              gm.state(room["players"], room["shots"], splashes, now), to=code)
                result = gm.match_result(room["players"])
                if result:
                    room.update(status="finished", result=result, shots=[])
                    socketio.emit("game_over", rm.snapshot(code), to=code)
                    return

    def own_match(data):
        """Return (room, player) only if this connection is playing in a match."""
        token = data.get("token")
        if not rm.valid_token(token):
            return None, None
        room = rm.rooms.get(rm.find_room_code(token))
        if not room or room["status"] not in ("playing", "finished"):
            return None, None
        player = room["players"][token]
        if player["sid"] != request.sid:
            return None, None
        return room, player

    def fail(message):
        emit("error_message", {"message": message})
        return {"ok": False, "message": message}

    def drop(code, token):
        """Remove a player and tell everyone left in the room."""
        player, new_host = rm.remove_player(code, token)
        if player is None:
            return
        socketio.server.leave_room(player["sid"], code, namespace="/")
        socketio.emit("player_left", {"name": player["name"]}, to=code)
        if new_host:
            socketio.emit("host_changed", {"name": new_host}, to=code)
        broadcast_lobby(code)

    def leave_other_rooms(token, keep=None):
        old = rm.find_room_code(token)
        if old and old != keep:
            drop(old, token)

    @socketio.on("create_room")
    def on_create(data=None):
        data = data if isinstance(data, dict) else {}
        token = data.get("token")
        if not rm.valid_token(token):
            return fail("Invalid session. Refresh the page.")
        with rm.lock:
            leave_other_rooms(token)
            code = rm.create_room(token, data.get("name"), request.sid)
            join_room(code)
            room = rm.snapshot(code)
        emit("room_created", room)
        return {"ok": True, "room": room}

    @socketio.on("join_room")
    def on_join(data=None):
        data = data if isinstance(data, dict) else {}
        token = data.get("token")
        code = str(data.get("code", "")).strip().upper()
        if not rm.valid_token(token):
            return fail("Invalid session. Refresh the page.")
        with rm.lock:
            try:
                # Check first, so a wrong code does not remove you from your room.
                rm.check_joinable(code, token)
                leave_other_rooms(token, keep=code)
                before = rm.rooms.get(code, {}).get("players", {}).get(token)
                old_sid = before["sid"] if before and before["connected"] else None
                is_new = rm.join_room(code, token, data.get("name"), request.sid)
            except rm.RoomError as error:
                return fail(str(error))
            # The same player opened elsewhere: retire the older connection.
            if old_sid and old_sid != request.sid:
                socketio.emit("session_replaced", to=old_sid)
                socketio.server.leave_room(old_sid, code, namespace="/")
            join_room(code)
            room = rm.snapshot(code)
            player = rm.rooms[code]["players"][token]
            you = player["name"]
            if is_new:
                socketio.emit("player_joined", {"name": you}, to=code)
            broadcast_lobby(code)
        emit("room_joined", room)
        return {"ok": True, "room": room, "you": you, "your_id": player["id"]}

    @socketio.on("start_game")
    def on_start(data=None):
        data = data if isinstance(data, dict) else {}
        token = data.get("token")
        if not rm.valid_token(token):
            return fail("Invalid session. Refresh the page.")
        with rm.lock:
            code = rm.find_room_code(token)
            try:
                rm.start_game(code, token, request.sid)
            except rm.RoomError as error:
                return fail(str(error))
            socketio.emit("game_started", rm.snapshot(code), to=code)
            socketio.start_background_task(game_loop, code, rm.rooms[code]["match"])
        return {"ok": True}

    @socketio.on("play_again")
    def on_play_again(data=None):
        data = data if isinstance(data, dict) else {}
        token = data.get("token")
        if not rm.valid_token(token):
            return fail("Invalid session. Refresh the page.")
        with rm.lock:
            code = rm.find_room_code(token)
            try:
                rm.play_again(code, token, request.sid)
            except rm.RoomError as error:
                return fail(str(error))
            broadcast_lobby(code)
        return {"ok": True}

    @socketio.on("player_move")
    def on_move(data=None):
        data = data if isinstance(data, dict) else {}
        with rm.lock:
            room, player = own_match(data)
            if player and room["status"] == "playing":
                gm.set_input(player, data.get("dx"), data.get("dy"))

    @socketio.on("player_shoot")
    def on_shoot(data=None):
        data = data if isinstance(data, dict) else {}
        with rm.lock:
            room, player = own_match(data)
            if player and room["status"] == "playing":
                gm.shoot(player, room["shots"], time.monotonic())

    @socketio.on("request_game_state")
    def on_state(data=None):
        data = data if isinstance(data, dict) else {}
        with rm.lock:
            room, player = own_match(data)
            if not player:
                return fail("You are not in a match.")
            return {"ok": True, "map": gm.map_data(), "state": gm.state(room["players"], now=time.monotonic())}

    @socketio.on("leave_room")
    def on_leave(data=None):
        data = data if isinstance(data, dict) else {}
        with rm.lock:
            token = data.get("token")
            code = rm.find_room_code(token) if rm.valid_token(token) else None
            # Only the connection that owns this player may remove it.
            if code and rm.rooms[code]["players"][token]["sid"] == request.sid:
                leave_room(code)
                drop(code, token)
        return {"ok": True}

    def expire(code, token, version):
        socketio.sleep(GRACE_SECONDS)
        with rm.lock:
            player = rm.rooms.get(code, {}).get("players", {}).get(token)
            if player and not player["connected"] and player["version"] == version:
                drop(code, token)

    @socketio.on("disconnect")
    def on_disconnect(reason=None):
        with rm.lock:
            for code, room in rm.rooms.items():
                for token, player in room["players"].items():
                    if player["sid"] == request.sid and player["connected"]:
                        player["connected"] = False
                        player.update(dx=0, dy=0)  # stand still while away
                        broadcast_lobby(code)
                        socketio.start_background_task(expire, code, token, player["version"])
                        return
