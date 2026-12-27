"""Run with: python test_phase4.py"""
import math
import time
import uuid

from app import app, socketio
from backend import game_manager as gm, room_manager as rm


def call(client, event, **data):
    return client.emit(event, data, callback=True)


# Spawns are clear, and diagonal speed equals straight speed.
assert not any(gm.blocked(x, y) for x, y in gm.SPAWNS)
for dx, dy in ((1, 0), (1, 1)):
    p = {"x": 100, "y": 60, "dx": 0, "dy": 0}
    gm.set_input(p, dx, dy)
    gm.move(p, 0.1)
    assert math.isclose(math.hypot(p["x"] - 100, p["y"] - 60), gm.SPEED * 0.1)

# Walls and the border stop a player.
p = {"x": 60, "y": 60, "dx": 0, "dy": 0}
gm.set_input(p, -1, 0)
for _ in range(200):
    gm.move(p, gm.TICK)
assert p["x"] >= 16 + gm.RADIUS
assert not gm.set_input(p, 50, 0) and not gm.set_input(p, "1", 0)

# Real events: the server moves the player, and other clients are told.
a, b = socketio.test_client(app), socketio.test_client(app)
t1, t2 = uuid.uuid4().hex, uuid.uuid4().hex
code = call(a, "create_room", token=t1)["room"]["code"]
call(b, "join_room", token=t2, code=code)
assert call(a, "start_game", token=t1)["ok"]
assert call(b, "request_game_state", token=t2)["ok"]

a.emit("player_move", {"token": t2, "dx": 1, "dy": 0})  # someone else's token
time.sleep(0.2)
assert rm.rooms[code]["players"][t2]["x"] == gm.SPAWNS[1][0]

b.get_received()
a.emit("player_move", {"token": t1, "dx": 1, "dy": 0})
time.sleep(0.3)
assert rm.rooms[code]["players"][t1]["x"] > gm.SPAWNS[0][0] + 20
assert any(m["name"] == "game_state_updated" for m in b.get_received())

call(a, "leave_room", token=t1)
call(b, "leave_room", token=t2)
print("Phase 4 tests passed")
