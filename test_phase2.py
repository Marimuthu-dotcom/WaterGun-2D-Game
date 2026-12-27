"""Run with: python test_phase2.py (takes a few seconds)"""
import time
import uuid

from app import app, socketio
from backend import room_manager as rm, socket_events

socket_events.GRACE_SECONDS = 0.5


def connect():
    return socketio.test_client(app)


def call(client, event, **data):
    return client.emit(event, data, callback=True)


tokens = [uuid.uuid4().hex for _ in range(5)]
clients = [connect() for _ in range(5)]

code = call(clients[0], "create_room", token=tokens[0], name="Host")["room"]["code"]
assert len(code) == 5
assert not call(clients[1], "join_room", token=tokens[1], code="ZZZZZ0")["ok"]
assert not call(clients[1], "join_room", token="bad", code=code)["ok"]
for i in (1, 2, 3):
    assert call(clients[i], "join_room", token=tokens[i], code=code.lower())["ok"]
assert "full" in call(clients[4], "join_room", token=tokens[4], code=code)["message"]

# Refresh: same token on a new connection is not a new player.
clients[1].disconnect()
clients[1] = connect()
assert call(clients[1], "join_room", token=tokens[1], code=code)["you"] == "Player 1"
time.sleep(1)
assert len(rm.rooms[code]["players"]) == 4

# Host disconnects for good: removed, and another player becomes host.
clients[0].disconnect()
time.sleep(1)
assert len(rm.rooms[code]["players"]) == 3
assert rm.rooms[code]["host"] != tokens[0]

# Creating a new room leaves the old one.
call(clients[3], "create_room", token=tokens[3])
assert len(rm.rooms[code]["players"]) == 2

# Started matches reject newcomers.
rm.rooms[code]["status"] = "playing"
assert not call(clients[4], "join_room", token=tokens[4], code=code)["ok"]

# Empty rooms are deleted.
for i in (1, 2, 3):
    call(clients[i], "leave_room", token=tokens[i])
assert rm.rooms == {}
print("Phase 2 tests passed")
