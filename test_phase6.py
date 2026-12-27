"""Run with: python test_phase6.py"""
import time
import uuid

from app import app, socketio
from backend import game_manager as gm, room_manager as rm


def call(client, event, **data):
    return client.emit(event, data, callback=True)


players = {"a": {"id": "a", "name": "A"}, "b": {"id": "b", "name": "B"}}
gm.spawn_players(players)
a, b = players["a"], players["b"]

# Ten hits eliminate; health never goes below zero.
events = gm.apply_hits([{"hit": "b"}] * 11, players)
assert b["hp"] == 0 and not b["alive"]
assert [n for n, _ in events].count("player_eliminated") == 1
assert not gm.shoot(b, [], 100.0)
x = b["x"]
gm.set_input(b, -1, 0)
gm.move(b, 0.1)
assert b["x"] == x

# Healing: 40 HP, capped, with a cooldown. The dead cannot heal.
a["x"], a["y"] = gm.HEAL_SPOTS[0]
b["x"], b["y"] = gm.HEAL_SPOTS[0]
assert gm.apply_healing(players, 50.0) == []  # full health, dead player
a["hp"] = 100
assert gm.apply_healing(players, 50.0)[0][1]["hp"] == 140
assert gm.apply_healing(players, 55.0) == []
assert gm.apply_healing(players, 61.0) and a["hp"] == 180
assert gm.apply_healing(players, 72.0) and a["hp"] == 200
assert not any(gm.blocked(*spot) for spot in gm.HEAL_SPOTS)

# Real events: a shot from one player lowers the other's health.
one, two = socketio.test_client(app), socketio.test_client(app)
t1, t2 = uuid.uuid4().hex, uuid.uuid4().hex
code = call(one, "create_room", token=t1)["room"]["code"]
call(two, "join_room", token=t2, code=code)
assert call(one, "start_game", token=t1)["ok"]
target = rm.rooms[code]["players"][t2]
target.update(x=200, y=60)
two.get_received()
one.emit("player_shoot", {"token": t1})
time.sleep(0.6)
assert target["hp"] == 180
assert "player_damaged" in [m["name"] for m in two.get_received()]
call(one, "leave_room", token=t1)
call(two, "leave_room", token=t2)
print("Phase 6 tests passed")
