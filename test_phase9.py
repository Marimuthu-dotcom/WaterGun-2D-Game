"""Run with: python test_phase9.py"""
from app import app, server_options

assert server_options({})["host"] == "127.0.0.1"
assert server_options({})["debug"] is False
assert server_options({"WW_DEBUG": "1"})["debug"] is True
lan = server_options({"WW_LAN": "1", "WW_DEBUG": "1"})
assert lan["host"] == "0.0.0.0" and lan["debug"] is False
client = app.test_client()
for path in ("/", "/lobby/ABCDE", "/game/ABCDE"):
    page = client.get(path)
    assert page.status_code == 200 and "<svg" in page.get_data(as_text=True), path
print("Phase 9 tests passed")
