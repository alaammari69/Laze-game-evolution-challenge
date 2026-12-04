import asyncio, re, sqlite3, time
from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from game import Game

DB = Path(__file__).parent / "scores.db"
app = FastAPI(title="Laser Maze Evolution")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


with db() as c:
    c.execute("""CREATE TABLE IF NOT EXISTS scores(id INTEGER PRIMARY KEY AUTOINCREMENT,
                 nick TEXT NOT NULL, score INTEGER NOT NULL, created REAL NOT NULL)""")


def save_score(nick, score):
    with db() as c:
        c.execute("INSERT INTO scores(nick,score,created) VALUES(?,?,?)", (nick, score, time.time()))


@app.get("/api/scores")
def top_scores(limit: int = 10):
    with db() as c:
        rows = c.execute("SELECT nick,score FROM scores ORDER BY score DESC LIMIT ?",
                         (min(max(limit, 1), 50),)).fetchall()
    return [{"n": r["nick"], "s": r["score"]} for r in rows]


@app.websocket("/ws")
async def ws(sock: WebSocket):
    """Protocol  client->server: {t:'start',nick,width?,height?,enemies?} {t:'move',dx,dy} {t:'shoot'}
                 server->client: snapshot dict (see Game.snapshot) ~20x per second."""
    await sock.accept()
    st = {"game": None, "nick": "anon", "saved": False, "sent_end": False}

    async def ticker():
        last = time.monotonic()
        while True:
            await asyncio.sleep(0.05)
            now = time.monotonic()
            g = st["game"]
            if g and not st["sent_end"]:
                g.tick(now - last)
                if g.status == "won" and not st["saved"]:
                    st["saved"] = True
                    save_score(st["nick"], g.final)     # score is computed server-side
                await sock.send_json(g.snapshot())
                st["sent_end"] = g.status != "playing"
            last = now

    task = asyncio.create_task(ticker())
    try:
        while True:
            m = await sock.receive_json()
            g, t = st["game"], m.get("t")
            if t == "start":
                st.update(game=Game(width=m.get("width"), height=m.get("height"),
                                     enemies=m.get("enemies")), saved=False, sent_end=False,
                          nick=re.sub(r"[^\w \-]", "", str(m.get("nick", "anon")))[:12].strip() or "anon")
            elif g and t == "move" and m.get("dx") in (-1, 0, 1) and m.get("dy") in (-1, 0, 1) \
                    and abs(m["dx"]) + abs(m["dy"]) == 1:
                g.move(m["dx"], m["dy"])
            elif g and t == "shoot":
                g.shoot()
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        task.cancel()


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)