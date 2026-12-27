"""Run with: python test_phase8.py (takes a few seconds)"""
import time
import uuid

from app import app, socketio
from backend import room_manager as rm, socket_events

socket_events.GRACE_SECONDS = 0.5


def call(client, event, **data):
    return client.emit(event, data, callback=True)


def connect():
    return socketio.test_client(app)


one, two = connect(), connect()
t1, t2 = uuid.uuid4().hex, uuid.uuid4().hex
code = call(one, "create_room", token=t1)["room"]["code"]
call(two, "join_room", token=t2, code=code)

# A second connection with the same token replaces the first.
one.get_received()
copy = connect()
assert call(copy, "join_room", token=t1, code=code)["ok"]
assert "session_replaced" in [m["name"] for m in one.get_received()]
assert len(rm.rooms[code]["players"]) == 2
one.disconnect()  # closing the old tab must not remove the player
time.sleep(1)
assert rm.rooms[code]["players"][t1]["connected"]

# Many quick refreshes during a match never add or lose players.
assert call(copy, "start_game", token=t1)["ok"]
for _ in range(5):
    two.disconnect()
    two = connect()
    assert call(two, "join_room", token=t2, code=code)["ok"]
time.sleep(1)
assert len(rm.rooms[code]["players"]) == 2
assert rm.rooms[code]["status"] == "playing"

# Gone for longer than the grace time: removed, and the other player wins.
two.disconnect()
time.sleep(1)
assert rm.rooms[code]["status"] == "finished"
assert not call(connect(), "join_room", token=t2, code=code)["ok"]

# When everyone is gone, the room is deleted.
copy.disconnect()
time.sleep(1)
assert rm.rooms == {}
print("Phase 8 tests passed")
