"""Run with: python test_phase1.py"""
from app import app

client = app.test_client()
page = client.get("/")
assert page.status_code == 200
for text in ("Create Room", "Join Room", "Be the last one standing!"):
    assert text in page.get_data(as_text=True), text
for path in ("/static/css/style.css", "/static/js/main.js"):
    assert client.get(path).status_code == 200, path
assert client.get("/nope").status_code == 404
print("Phase 1 tests passed")
