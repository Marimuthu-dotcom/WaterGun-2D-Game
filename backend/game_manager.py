"""Arena layout and movement. The server owns every player position."""
import math

WIDTH, HEIGHT = 960, 640
RADIUS = 15          # player size
SPEED = 180          # pixels per second
TICK = 1 / 30        # seconds between server updates

# Each wall is [x, y, width, height]. The browser draws this same list.
WALLS = [
    # outer border
    [0, 0, 960, 16], [0, 624, 960, 16], [0, 0, 16, 640], [944, 0, 16, 640],
    # vertical divider with two doorways
    [470, 16, 20, 94], [470, 210, 20, 220], [470, 530, 20, 94],
    # horizontal divider with two doorways
    [16, 310, 174, 20], [290, 310, 180, 20], [490, 310, 180, 20], [770, 310, 174, 20],
    # obstacles
    [190, 130, 90, 50], [690, 130, 50, 90], [200, 440, 50, 90], [680, 470, 90, 50],
]
SPAWNS = [(60, 60), (900, 580), (900, 60), (60, 580)]
SHOT_SPEED = 420     # pixels per second
SHOT_RANGE = 400     # pixels before a drop disappears
SHOT_RADIUS = 5
COOLDOWN = 0.4       # seconds between shots
MAX_HP = 200
DAMAGE = 20
HEAL = 40
HEAL_COOLDOWN = 10   # seconds, per player
HEAL_RADIUS = 28
HEAL_SPOTS = [(420, 265), (540, 375)]
COLORS = ["#f97316", "#0284c7", "#16a34a", "#9333ea"]


def map_data():
    return {"width": WIDTH, "height": HEIGHT, "radius": RADIUS, "walls": WALLS,
            "max_hp": MAX_HP, "heal_spots": HEAL_SPOTS, "heal_radius": HEAL_RADIUS}


def spawn_players(players):
    """Give every player a start position, colour and empty input."""
    for index, player in enumerate(players.values()):
        x, y = SPAWNS[index]
        player.update(x=x, y=y, dx=0, dy=0, fx=1, fy=0, color=COLORS[index], last_shot=0.0,
                      hp=MAX_HP, alive=True, heal_ready=0.0)


def set_input(player, dx, dy):
    """Accept only -1, 0 or 1. The browser never sends a position."""
    if not all(type(v) is int and v in (-1, 0, 1) for v in (dx, dy)):
        return False
    player["dx"], player["dy"] = dx, dy
    if dx or dy:
        length = math.hypot(dx, dy)
        player["fx"], player["fy"] = dx / length, dy / length  # facing
    return True


def blocked(x, y, radius=RADIUS):
    """Does a circle at (x, y) touch any wall?"""
    for wx, wy, ww, wh in WALLS:
        near_x = max(wx, min(x, wx + ww))
        near_y = max(wy, min(y, wy + wh))
        if math.hypot(x - near_x, y - near_y) < radius:
            return True
    return False


def move(player, seconds):
    length = math.hypot(player["dx"], player["dy"])
    if not length or not player.get("alive", True):
        return
    step = SPEED * seconds / length  # diagonal is no faster
    # One axis at a time, so players slide along walls.
    new_x = player["x"] + player["dx"] * step
    if not blocked(new_x, player["y"]):
        player["x"] = new_x
    new_y = player["y"] + player["dy"] * step
    if not blocked(player["x"], new_y):
        player["y"] = new_y


def shoot(player, shots, now):
    """Add a water drop, unless the player is still cooling down."""
    if not player.get("alive", True) or now - player["last_shot"] < COOLDOWN:
        return False
    player["last_shot"] = now
    # Start at the centre, so nobody can shoot from the far side of a wall.
    shots.append({"owner": player["id"], "x": player["x"], "y": player["y"],
                  "fx": player["fx"], "fy": player["fy"], "travelled": 0.0})
    return True


def update_shots(shots, players, seconds):
    """Move every drop. Returns (drops still flying, splashes)."""
    flying, splashes = [], []
    for shot in shots:
        distance = SHOT_SPEED * seconds
        steps = max(1, math.ceil(distance / 6))  # small steps: no skipping
        for _ in range(steps):
            shot["x"] += shot["fx"] * distance / steps
            shot["y"] += shot["fy"] * distance / steps
            shot["travelled"] += distance / steps
            hit = next((p for p in players.values()
                        if p["id"] != shot["owner"] and p.get("alive", True)
                        and math.hypot(p["x"] - shot["x"], p["y"] - shot["y"])
                        <= RADIUS + SHOT_RADIUS), None)
            if hit or blocked(shot["x"], shot["y"], SHOT_RADIUS) or shot["travelled"] >= SHOT_RANGE:
                splashes.append({"x": round(shot["x"], 1), "y": round(shot["y"], 1),
                                 "hit": hit["id"] if hit else None})
                break
        else:
            flying.append(shot)
    return flying, splashes


def apply_hits(splashes, players):
    """Take health for every drop that hit. Returns events to announce."""
    events = []
    by_id = {p["id"]: p for p in players.values()}
    for splash in splashes:
        target = by_id.get(splash["hit"])
        if not target or not target["alive"]:
            continue
        target["hp"] = max(0, target["hp"] - DAMAGE)
        events.append(("player_damaged", {"id": target["id"], "hp": target["hp"]}))
        if target["hp"] == 0:
            target.update(alive=False, dx=0, dy=0)
            events.append(("player_eliminated", {"id": target["id"], "name": target["name"]}))
    return events


def apply_healing(players, now):
    """Heal living, hurt players who stand on a spot and are not cooling down."""
    events = []
    for p in players.values():
        if not p["alive"] or p["hp"] >= MAX_HP or now < p["heal_ready"]:
            continue
        if any(math.hypot(p["x"] - x, p["y"] - y) <= HEAL_RADIUS for x, y in HEAL_SPOTS):
            amount = min(HEAL, MAX_HP - p["hp"])
            p["hp"] += amount
            p["heal_ready"] = now + HEAL_COOLDOWN
            events.append(("player_healed", {"id": p["id"], "hp": p["hp"], "amount": amount}))
    return events


def match_result(players):
    """Return None while two or more are alive, else the winner or a draw."""
    alive = [p for p in players.values() if p["alive"]]
    if len(alive) > 1:
        return None
    if alive:
        return {"winner": alive[0]["name"], "winner_id": alive[0]["id"]}
    return {"winner": None, "winner_id": None}


def state(players, shots=(), splashes=(), now=0.0):
    keys = ("id", "name", "color", "connected", "fx", "fy", "hp", "alive")
    drops = [{"x": round(s["x"], 1), "y": round(s["y"], 1)} for s in shots]
    return {"shots": drops, "splashes": list(splashes), "players": [
        {**{k: p[k] for k in keys}, "x": round(p["x"], 1), "y": round(p["y"], 1),
         "heal_wait": math.ceil(max(0, p["heal_ready"] - now))}
        for p in players.values()
    ]}
