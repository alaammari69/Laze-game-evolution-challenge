"""Pure game logic. No web code, no rendering: import it from anywhere (server, tests, CLI)."""
import math
import random
from collections import deque
from dataclasses import dataclass, field

DEFAULT_W, DEFAULT_H = 21, 13      # maze size in tiles
MIN_SIZE, MAX_SIZE = 9, 61         # allowed range (always odd, the carver needs it)
EFFECTS = ["bonus", "bonus", "malus", "rev", "inv", "tele", "time+", "time-", "rapid"]
LABELS = {"bonus": "+100 pts", "malus": "-50 pts", "rev": "CONTROLS REVERSED",
          "inv": "POINTS INVERTED", "tele": "TELEPORT!", "time+": "+6 s",
          "time-": "-6 s", "rapid": "RAPID FIRE"}
START_TIME, MOVE_CD, SHOT_CD, RAPID_CD, REROLL_EVERY = 90.0, 0.12, 0.35, 0.12, 10.0
DIRS4 = ((1, 0), (-1, 0), (0, 1), (0, -1))

# enemies
ENEMY_STEP = {"chaser": 0.34, "patrol": 0.45}   # seconds per tile (player: 0.12)
AGGRO_DIST = 9                                  # chasers hunt when path-distance <= this
HIT_PENALTY, KILL_BONUS = 75, 50
HIT_INVULN, STUN, RESPAWN = 1.5, 1.0, 8.0
MAX_ENEMIES = 30


def clamp_size(v, default):
    """Any input -> odd int within [MIN_SIZE, MAX_SIZE]."""
    try:
        v = int(v)
    except (TypeError, ValueError):
        v = default
    v = max(MIN_SIZE, min(MAX_SIZE, v))
    return v if v % 2 else v - 1


def gen_maze(rng, w=DEFAULT_W, h=DEFAULT_H, doors=None, walls=None, loops=None):
    """# wall, . floor, x/y breakable wall (y = trap), D door, E exit. Start is always (1,1).
    doors/walls/loops default to values scaled with the maze area."""
    area = w * h
    doors = max(3, area // 34) if doors is None else doors
    walls = max(2, area // 45) if walls is None else walls
    loops = max(3, area // 27) if loops is None else loops
    m = [['#'] * w for _ in range(h)]
    st = [(1, 1)]
    m[1][1] = '.'
    while st:                                           # randomized DFS carving
        x, y = st[-1]
        n = [(dx, dy) for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2))
             if 0 < x + dx < w - 1 and 0 < y + dy < h - 1 and m[y + dy][x + dx] == '#']
        if not n:
            st.pop()
            continue
        dx, dy = rng.choice(n)
        m[y + dy // 2][x + dx // 2] = '.'
        m[y + dy][x + dx] = '.'
        st.append((x + dx, y + dy))
    cand = [(x, y) for y in range(1, h - 1) for x in range(1, w - 1)
            if m[y][x] == '#' and ((m[y][x - 1] == '.' and m[y][x + 1] == '.') or
                                   (m[y - 1][x] == '.' and m[y + 1][x] == '.'))]
    rng.shuffle(cand)
    for x, y in cand[:loops]:                           # loops -> real shortcuts
        m[y][x] = '.'
    for x, y in cand[loops:loops + walls]:              # breakable walls, 30% traps
        m[y][x] = 'y' if rng.random() < .3 else 'x'
    dist, q = {(1, 1): 0}, deque([(1, 1)])
    while q:                                            # BFS over floors only
        x, y = q.popleft()
        for dx, dy in DIRS4:
            p = (x + dx, y + dy)
            if m[p[1]][p[0]] == '.' and p not in dist:
                dist[p] = dist[(x, y)] + 1
                q.append(p)
    order = list(dist)                                  # BFS order
    ex, ey = order[-1]                                  # farthest tile = exit
    far = [p for p in order if dist[p] > 3 and p != (ex, ey)]
    rng.shuffle(far)
    for x, y in far[:doors]:
        m[y][x] = 'D'
    m[ey][ex] = 'E'
    return m


@dataclass
class Enemy:
    x: int
    y: int
    kind: str                                   # "chaser" | "patrol"
    cd: float = 0.0                             # time until next step
    stun: float = 0.0
    aggro: bool = False
    path: list = field(default_factory=list)    # patrol: precomputed shortest path


class Game:
    def __init__(self, seed=None, width=DEFAULT_W, height=DEFAULT_H, enemies=None):
        self.rng = random.Random(seed)
        self.w, self.h = clamp_size(width, DEFAULT_W), clamp_size(height, DEFAULT_H)
        self.grid = gen_maze(self.rng, self.w, self.h)
        self.px, self.py = 1, 1
        self.fx_, self.fy_ = 1, 0                       # facing
        self.doors = {(x, y): self._roll() for y, r in enumerate(self.grid)
                      for x, c in enumerate(r) if c == 'D'}
        self.fx = {"rev": 0.0, "inv": 0.0, "rapid": 0.0}
        self.score = 0
        # time limit grows with the maze area (90 s at the default size)
        self.time_left = float(max(45, min(300, round(START_TIME * self.w * self.h / (DEFAULT_W * DEFAULT_H)))))
        self.status, self.bonus, self.final = "playing", 0, None
        self.hist, self.events, self.beam = [], [], None
        self.cd_move = self.cd_shot = 0.0
        self.since_roll = 0.0
        # enemies live on the maze graph (nodes = walkable tiles, edges = 4-neighbours)
        self._ver = 0                                   # bumped when walls get destroyed
        self._flow_key, self._flow_d = None, {}
        self.hit_cd, self.respawns, self.enemies = 0.0, [], []
        try:
            n = int(enemies)
        except (TypeError, ValueError):
            n = max(2, self.w * self.h // 90)           # 3 at the default size
        for i in range(max(0, min(MAX_ENEMIES, n))):
            self._spawn("chaser" if i % 2 == 0 else "patrol")

    # ---- helpers -------------------------------------------------------
    def _roll(self):
        return self.rng.choice(EFFECTS)

    def _ev(self, kind, text=None):
        self.events.append({"k": kind, "text": text})

    def _cell(self, x, y):
        return self.grid[y][x] if 0 <= y < self.h and 0 <= x < self.w else None

    # ---- graph / enemies -----------------------------------------------
    def _walkable(self, x, y):
        c = self._cell(x, y)
        return c is not None and c not in "#xyE"       # doors are walkable for enemies

    def _neighbors(self, x, y):
        for dx, dy in DIRS4:
            if self._walkable(x + dx, y + dy):
                yield (x + dx, y + dy)

    def bfs(self, src):
        """Breadth-first search: shortest-path distance and parent for every reachable tile."""
        dist, parent, q = {src: 0}, {src: None}, deque([src])
        while q:
            u = q.popleft()
            for v in self._neighbors(*u):
                if v not in dist:
                    dist[v], parent[v] = dist[u] + 1, u
                    q.append(v)
        return dist, parent

    def _flow(self):
        """Distance-to-player map (one BFS shared by ALL chasers), cached until the
        player changes tile or the graph changes."""
        key = (self.px, self.py, self._ver)
        if key != self._flow_key:
            self._flow_key, self._flow_d = key, self.bfs((self.px, self.py))[0]
        return self._flow_d

    def _spawn(self, kind):
        d, _ = self.bfs((self.px, self.py))
        taken = {(e.x, e.y) for e in self.enemies}
        far = max(d.values())
        cand = [p for p, v in d.items() if v >= min(10, far // 2) and p not in taken]
        if cand:
            x, y = self.rng.choice(cand)
            self.enemies.append(Enemy(x, y, kind, cd=self.rng.random() * ENEMY_STEP[kind]))

    def _enemy_at(self, x, y):
        return next((e for e in self.enemies if e.x == x and e.y == y), None)

    def _check_hit(self):
        if self.hit_cd > 0 or self.status != "playing":
            return
        e = self._enemy_at(self.px, self.py)
        if e:
            self.score -= HIT_PENALTY
            self.hit_cd, e.stun = HIT_INVULN, STUN
            self._ev("hit", f"ENEMY HIT! -{HIT_PENALTY}")

    def _patrol_path(self, e):
        """Pick a random waypoint and return the shortest path to it (via BFS parents)."""
        dist, parent = self.bfs((e.x, e.y))
        far = [p for p, v in dist.items() if 5 <= v <= 20] or [p for p, v in dist.items() if v > 0]
        if not far:
            return []
        node, path = self.rng.choice(far), []
        while parent[node] is not None:
            path.append(node)
            node = parent[node]
        return path[::-1]

    def _update_enemies(self, dt):
        self.hit_cd = max(0.0, self.hit_cd - dt)
        for r in self.respawns[:]:
            r[0] -= dt
            if r[0] <= 0:
                self.respawns.remove(r)
                self._spawn(r[1])
        flow = self._flow()
        for e in self.enemies:
            e.stun = max(0.0, e.stun - dt)
            e.cd -= dt
            if e.stun > 0 or e.cd > 0:
                continue
            e.cd = ENEMY_STEP[e.kind]
            d = flow.get((e.x, e.y))
            e.aggro = e.kind == "chaser" and d is not None and d <= AGGRO_DIST
            if e.aggro:                                 # descend the distance field
                taken = {(o.x, o.y) for o in self.enemies if o is not e}
                opts = [p for p in self._neighbors(e.x, e.y) if p not in taken and flow.get(p, 1e9) < d]
                if opts:
                    e.x, e.y = min(opts, key=lambda p: flow[p])
            else:                                       # follow a shortest path to a waypoint
                if not e.path:
                    e.path = self._patrol_path(e)
                if e.path:
                    e.x, e.y = e.path.pop(0)
        self._check_hit()

    # ---- player actions ------------------------------------------------
    def move(self, dx, dy):
        if self.status != "playing" or self.cd_move > 0:
            return
        self.cd_move = MOVE_CD
        if self.fx["rev"] > 0:
            dx, dy = -dx, -dy
        self.fx_, self.fy_ = dx, dy
        nx, ny = self.px + dx, self.py + dy
        t = self._cell(nx, ny)
        if t is None or t in "#xy":
            return
        self.px, self.py = nx, ny
        if t == 'D':
            self._open_door(nx, ny)
        elif t == 'E':
            self._finish(True)
        self._check_hit()

    def shoot(self):
        if self.status != "playing" or self.cd_shot > 0:
            return
        self.cd_shot = RAPID_CD if self.fx["rapid"] > 0 else SHOT_CD
        self._ev("shoot")
        x, y = self.px, self.py
        while True:
            x, y = x + self.fx_, y + self.fy_
            t = self._cell(x, y)
            if t is None or t in "#DE":
                break
            en = self._enemy_at(x, y)
            if en:                                      # laser hits the first enemy in line
                self.enemies.remove(en)
                self.respawns.append([RESPAWN, en.kind])
                self.score += KILL_BONUS
                self._ev("kill", f"ENEMY DOWN +{KILL_BONUS}")
                break
            if t == 'x':
                self.grid[y][x] = '.'
                self._ver += 1
                self._ev("wall", "WALL DESTROYED")
                break
            if t == 'y':
                self.grid[y][x] = '.'
                self._ver += 1
                self.time_left -= 5
                self._ev("trap", "TRAP! -5 s")
                break
        self.beam = {"x1": self.px, "y1": self.py,
                     "x2": x - self.fx_ * .5, "y2": y - self.fy_ * .5, "ttl": 0.1}

    # ---- rules ---------------------------------------------------------
    def _open_door(self, x, y):
        e = self.doors.pop((x, y))
        self.grid[y][x] = '.'
        self.hist = (self.hist + [e])[-3:]
        s = -1 if self.fx["inv"] > 0 else 1
        if e == "bonus":
            self.score += 100 * s
        elif e == "malus":
            self.score -= 50 * s
        elif e == "rev":
            self.fx["rev"] = 6
        elif e == "inv":
            self.fx["inv"] = 8
        elif e == "tele":
            floors = [(i, j) for j in range(self.h) for i in range(self.w) if self.grid[j][i] == '.']
            self.px, self.py = self.rng.choice(floors)
        elif e == "time+":
            self.time_left += 6
        elif e == "time-":
            self.time_left -= 6
        elif e == "rapid":
            self.fx["rapid"] = 10
        self._ev(e, LABELS[e])
        if self.hist == ["bonus"] * 3:                  # secret sequence
            self.score += 300
            self.fx["rapid"] = 15
            self.hist = []
            self._ev("combo", "SECRET: TRIPLE BONUS +300!")

    def _finish(self, win):
        self.status = "won" if win else "lost"
        if win:
            self.bonus = max(0, math.ceil(self.time_left)) * 5
            self.final = self.score + self.bonus
        self._ev("win" if win else "lose")

    def tick(self, dt):
        if self.status != "playing":
            return
        self.time_left -= dt
        self.cd_move = max(0, self.cd_move - dt)
        self.cd_shot = max(0, self.cd_shot - dt)
        for k in self.fx:
            self.fx[k] = max(0, self.fx[k] - dt)
        if self.beam:
            self.beam["ttl"] -= dt
            if self.beam["ttl"] <= 0:
                self.beam = None
        self.since_roll += dt
        if self.since_roll >= REROLL_EVERY:             # doors change over time
            self.since_roll = 0
            self.doors = {p: self._roll() for p in self.doors}
            self._ev("reroll", "DOORS SHIFTED!")
        self._update_enemies(dt)
        if self.time_left <= 0:
            self._finish(False)

    def snapshot(self):
        """Everything a renderer needs. Door effects are NOT included (they're secret)."""
        ev, self.events = self.events, []
        return {"width": self.w, "height": self.h, "grid": ["".join(r) for r in self.grid],
                "player": {"x": self.px, "y": self.py},
                "face": {"x": self.fx_, "y": self.fy_},
                "score": self.score, "time_left": round(max(0, self.time_left), 1),
                "fx": {k: round(v, 1) for k, v in self.fx.items()},
                "status": self.status, "bonus": self.bonus, "final": self.final,
                "beam": self.beam, "events": ev, "invuln": self.hit_cd > 0,
                "enemies": [{"x": e.x, "y": e.y, "kind": e.kind, "stun": e.stun > 0, "aggro": e.aggro}
                            for e in self.enemies]}