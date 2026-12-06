# Laser Maze Evolution — Nuit de l'Info 2026 (Lasergame Evolution challenge)

# deployed link: https://laze-game-evolution-challenge-2.onrender.com/

<img src="image.png" alt="Game screenshot" width="700">

A 2.5D neon maze: walk through doors with hidden effects that change over time, shoot walls to create shortcuts, avoid (or take down) enemies, and find the exit before the timer runs out.

> Free hosting goes to sleep after inactivity: the first load can take about 1 minute. Thank you for your patience.

## How to play
1. Open the link, enter a **nickname**, choose a **difficulty** (Easy / Medium / Hard / Custom), then click **START**.
2. **Movement**: arrow keys or ZQSD/WASD (the W A S D keys). **Shoot**: SPACE (in the direction you are facing).
3. Reach the green **E** tile (the exit) before time runs out. Final score = points + 5 × remaining seconds.
4. Options: **Glow** (neon effect, turn it off if the game lags), **Follow cam** (camera that follows the player, useful in large mazes).
5. The **global leaderboard (Top 10)** is shown on the right; only wins are recorded.

## Hidden actions and sequences (summary)
All doors (translucent cyan) look the same. Each door has a randomly drawn effect, **re-drawn every 10 seconds** for doors that haven't been opened yet ("DOORS SHIFTED!").

| Effect | Result |
|---|---|
| +100 points (2 chances in 9, the most common) | +100 |
| −50 points | −50 |
| Reversed controls | 6 s (the player turns yellow) |
| Reversed points | 8 s: bonuses/penalties from doors opened during this time are inverted |
| Teleportation | random free tile |
| +6 s / −6 s | changes the timer |
| Rapid fire | 10 s of fast fire rate |

- **Secret sequence**: open **3 "+100" doors in a row** → **+300** bonus and **15 s of rapid fire** (message "SECRET: TRIPLE BONUS").
- **Destructible walls** (magenta outline): one shot destroys them to create a shortcut. About 30% are **traps** (identical to the eye): −5 s when you destroy them.
- **Enemies**: *chasers* (red triangles) that pursue the player along the shortest path when they are within 9 tiles of path distance, and *patrollers* (purple diamonds) that roam the maze. Contact: −75 points (1.5 s of invulnerability). One shot takes them down: +50 points (they respawn after 8 s).
- The time limit depends on the maze size (90 s for 21×13).

| Difficulty | Size | Enemies |
|---|---|---|
| Easy | 17×11 | 2 |
| Medium | 21×13 | 3 |
| Hard | 31×19 | 8 |
| Custom | 9–61 (odd) | 0–30 |

## Technical details
- **Backend**: Python / FastAPI. All the game logic (randomly generated maze, rules, enemies using BFS graph traversal, scoring) is in `game.py` and runs server-side; the client only sends key presses and displays the state (WebSocket). The score is computed by the server, not by the browser.
- **Leaderboard**: SQLite (`scores.db`), API `GET /api/scores`.
- **Front end**: three.js (2.5D rendering, bloom effect) in `static/index3d.html`; Canvas 2D version in `static/index.html`.
- **Run locally**: `pip install -r requirements.txt` then `python main.py` → http://127.0.0.1:8000

## Not implemented
Multiplayer, spectator view, enemies that shoot, additional game modes, touch controls.

## Credits
- three.js (MIT license) loaded via CDN.
- Music: <<TO FILL IN: title, author, royalty-free license, link>>.
- Sound effects: generated in the browser (Web Audio API), no external files.
- Team: <<TO FILL IN>>.
- Code written with the help of an AI assistant (Claude, Anthropic).
