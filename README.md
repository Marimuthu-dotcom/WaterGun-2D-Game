# WATER WARS

A 2D top-down water-gun game for 2 to 4 players in the browser.
HTML, Tailwind CSS, Vanilla JavaScript, Canvas, Flask and Flask-SocketIO.
No login and no database.

## Run on Windows (PowerShell, inside the WATER_WARS folder)

First time only:

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt

If activation is blocked, run this first (affects this window only):

    Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned

Every time:

    .\.venv\Scripts\Activate.ps1
    python app.py

Open http://localhost:5000 in Chrome. Stop with Ctrl+C.
Internet is needed for Tailwind and the Roboto font. The Socket.IO client is included in static/js.

## Play on several laptops (same Wi-Fi)

    $env:WW_LAN="1"
    python app.py

Run `ipconfig` and find your IPv4 Address. Others open http://THAT-ADDRESS:5000.
If Windows Firewall asks, allow Python on Private networks only.
Use this only on a network you trust. Some college Wi-Fi blocks device-to-device traffic.
To go back to this PC only: close the window, or run `Remove-Item Env:WW_LAN`.

## How to play
- Create a room, share the 5-character code, and the host clicks Start Game.
- Move: W A S D or arrow keys. Shoot: hold Space (towards your last movement).
- 200 HP. Each hit takes 20. Green spots heal 40 (10 second cooldown).
- Last player standing wins.

To test on one PC, use separate windows side by side. Do not use "Duplicate tab".

## Refresh and disconnect rules
- A refresh keeps your place. You have 10 seconds to reconnect.
- While away in a match you stand still and can still be hit.
- After 10 seconds you are removed. If one player remains, they win.
- Restarting the server erases all rooms.

## Files
| File | Purpose |
|---|---|
| app.py | Starts the server and serves the pages |
| backend/room_manager.py | Rooms, players, host, start and restart |
| backend/game_manager.py | Map, movement, shots, damage, healing, winner |
| backend/socket_events.py | Socket.IO events and the game loop |
| templates/ | Home, lobby and match pages |
| static/js/socket.js | Connection, player token, shared messages |
| static/js/main.js, lobby.js, game.js | Logic for each page |
| static/js/renderer.js | Canvas drawing |

## How the browser and server talk
The browser sends requests (create_room, join_room, start_game, player_move,
player_shoot, play_again). The server checks each one, updates the game about
30 times a second and sends game_state_updated to that room only.
The browser never sends positions, health or results.

## Differences from the specification
- Healing is automatic on a spot, so there is no player_heal event.
- play_again was added for the result screen.
- Aiming follows movement. There is no mouse aiming.
- There are no sounds.

## Tests

    1..9 | ForEach-Object { python "test_phase$_.py" }
