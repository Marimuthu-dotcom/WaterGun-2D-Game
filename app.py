"""WATER WARS - application entry point."""
import os

from flask import Flask, render_template
from flask_socketio import SocketIO

from backend.socket_events import register_events

app = Flask(__name__)
# "threading" mode works on Windows; simple-websocket adds WebSocket support.
socketio = SocketIO(app, async_mode="threading")
register_events(socketio)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/lobby/<code>")
def lobby(code):
    return render_template("lobby.html", code=code.upper()[:5])


@app.route("/game/<code>")
def game(code):
    return render_template("game.html", code=code.upper()[:5])


def server_options(env):
    """Private to this PC unless WW_LAN=1. Debug mode is never exposed to a network."""
    lan = env.get("WW_LAN") == "1"
    return {
        "host": "0.0.0.0" if lan else "127.0.0.1",
        "port": 5000,
        "debug": env.get("WW_DEBUG") == "1" and not lan,
        "allow_unsafe_werkzeug": True,  # development server, for a class demo only
    }


if __name__ == "__main__":
    print("Open http://localhost:5000 (Ctrl+C to stop)")
    socketio.run(app, **server_options(os.environ))
