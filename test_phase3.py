"""Run with: python test_phase3.py"""
import time
import uuid

from app import app, socketio
from backend import room_manager as rm


def call(client, event, **data):
    return client.emit(event, data, callback=True)


host, guest, late = (socketio.test_client(app) for _ in range(3))
t1, t2, t3 = (uuid.uuid4().hex for _ in range(3))

code = call(host, "create_room", token=t1, name="Asha")["room"]["code"]
assert "At least 2" in call(host, "start_game", token=t1)["message"]
assert call(guest, "join_room", token=t2, code=code)["ok"]
assert "Only the host" in call(guest, "start_game", token=t2)["message"]
assert not call(guest, "start_game", token=t1)["ok"]  # stolen token, wrong connection

players = rm.snapshot(code)["players"]
assert len(players) == 2 and t1 not in str(players) and t2 not in str(players)

host.get_received()
guest.get_received()
assert call(host, "start_game", token=t1)["ok"]
for client in (host, guest):
    assert "game_started" in [m["name"] for m in client.get_received()]
assert rm.rooms[code]["status"] == "playing"
assert not call(late, "join_room", token=t3, code=code)["ok"]

call(guest, "leave_room", token=t2)
time.sleep(0.2)
assert rm.rooms[code]["status"] == "finished"  # the one left wins
call(host, "leave_room", token=t1)
assert rm.rooms == {}
print("Phase 3 tests passed")
