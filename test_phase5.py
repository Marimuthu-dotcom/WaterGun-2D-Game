"""Run with: python test_phase5.py"""
import time
import uuid

from app import app, socketio
from backend import game_manager as gm, room_manager as rm


def call(client, event, **data):
    return client.emit(event, data, callback=True)


def player(pid, x, y):
    return {"id": pid, "x": x, "y": y, "fx": 1, "fy": 0, "last_shot": 0.0}


def fly(shooter, players):
    shots = []
    gm.shoot(shooter, shots, 10.0)
    splashes = []
    while shots:
        shots, new = gm.update_shots(shots, players, gm.TICK)
        splashes += new
    return splashes[0]


# Cooldown
p, shots = player("a", 60, 60), []
assert gm.shoot(p, shots, 10.0) and not gm.shoot(p, shots, 10.1)
assert gm.shoot(p, shots, 10.5) and len(shots) == 2

# Hits a player, stops at a wall, and fades at maximum range.
a, b = player("a", 60, 60), player("b", 260, 60)
assert fly(a, {"a": a, "b": b})["hit"] == "b"
behind = player("b", 530, 60)
a = player("a", 440, 60)
splash = fly(a, {"a": a, "b": behind})
assert splash["hit"] is None and splash["x"] < 475
a = player("a", 40, 260)
assert abs(fly(a, {"a": a})["x"] - (40 + gm.SHOT_RANGE)) < 8

# Real events
one, two = socketio.test_client(app), socketio.test_client(app)
t1, t2 = uuid.uuid4().hex, uuid.uuid4().hex
code = call(one, "create_room", token=t1)["room"]["code"]
call(two, "join_room", token=t2, code=code)
assert call(one, "start_game", token=t1)["ok"]
two.emit("player_shoot", {"token": t1})  # someone else's token
time.sleep(0.1)
assert rm.rooms[code]["shots"] == []
two.get_received()
for _ in range(10):
    one.emit("player_shoot", {"token": t1})
time.sleep(0.15)
assert len(rm.rooms[code]["shots"]) == 1  # spam is limited
assert any(m["name"] == "game_state_updated" and m["args"][0]["shots"]
           for m in two.get_received())
call(one, "leave_room", token=t1)
call(two, "leave_room", token=t2)
print("Phase 5 tests passed")
