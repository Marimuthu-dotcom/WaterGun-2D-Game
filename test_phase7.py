"""Run with: python test_phase7.py"""
import time
import uuid

from app import app, socketio
from backend import game_manager as gm, room_manager as rm


def call(client, event, **data):
    return client.emit(event, data, callback=True)


p = {"a": {"id": "a", "name": "A", "alive": True}, "b": {"id": "b", "name": "B", "alive": True}}
assert gm.match_result(p) is None
p["b"]["alive"] = False
assert gm.match_result(p)["winner"] == "A"
p["a"]["alive"] = False
assert gm.match_result(p)["winner"] is None  # draw

one, two = socketio.test_client(app), socketio.test_client(app)
t1, t2 = uuid.uuid4().hex, uuid.uuid4().hex
code = call(one, "create_room", token=t1, name="Asha")["room"]["code"]
call(two, "join_room", token=t2, code=code)
assert call(one, "start_game", token=t1)["ok"]
assert not call(one, "play_again", token=t1)["ok"]  # not over yet
two.get_received()
rm.rooms[code]["players"][t2].update(hp=20, x=200, y=60)
one.emit("player_shoot", {"token": t1})
time.sleep(0.6)
over = [m for m in two.get_received() if m["name"] == "game_over"]
assert len(over) == 1 and over[0]["args"][0]["result"]["winner"] == "Asha"
assert not call(two, "play_again", token=t2)["ok"]  # host only
assert call(one, "play_again", token=t1)["ok"]
assert rm.rooms[code]["status"] == "waiting"
assert call(one, "start_game", token=t1)["ok"]
assert rm.rooms[code]["players"][t2]["hp"] == gm.MAX_HP
call(one, "leave_room", token=t1)
call(two, "leave_room", token=t2)
assert rm.rooms == {}
print("Phase 7 tests passed")
