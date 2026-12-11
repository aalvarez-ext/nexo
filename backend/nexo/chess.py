"""Partidas de ajedrez contra Stockfish (el motor corre en el navegador; aquí solo se guardan)."""
from __future__ import annotations


from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import PlainTextResponse

from . import db

router = APIRouter(prefix="/api/chess")

SCHEMA = """
CREATE TABLE IF NOT EXISTS chess_games (
  id INTEGER PRIMARY KEY,
  player_color TEXT NOT NULL DEFAULT 'w',
  level INTEGER NOT NULL DEFAULT 4,
  time_base INTEGER NOT NULL DEFAULT 0,
  time_inc INTEGER NOT NULL DEFAULT 0,
  pgn TEXT NOT NULL DEFAULT '',
  fen TEXT NOT NULL DEFAULT '',
  moves INTEGER NOT NULL DEFAULT 0,
  clock_w INTEGER,
  clock_b INTEGER,
  status TEXT NOT NULL DEFAULT 'playing',
  result TEXT NOT NULL DEFAULT '*',
  reason TEXT NOT NULL DEFAULT '',
  hints INTEGER NOT NULL DEFAULT 0,
  undos INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  finished_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_chess_status ON chess_games(status, updated_at);
"""

STATUSES = {"playing", "won", "lost", "draw", "abandoned"}
FIELDS = {"pgn", "fen", "moves", "clock_w", "clock_b", "status", "result", "reason", "hints", "undos"}


def init() -> None:
    with db.tx() as con:
        con.executescript(SCHEMA)


def _game(con, gid: int) -> dict:
    g = db.row(con.execute("SELECT * FROM chess_games WHERE id = ?", (gid,)).fetchone())
    if not g:
        raise HTTPException(404, "partida no encontrada")
    return g


@router.get("/games")
def games(limit: int = 50):
    with db.tx() as con:
        items = db.rows(con.execute(
            "SELECT * FROM chess_games ORDER BY CASE status WHEN 'playing' THEN 0 ELSE 1 END, updated_at DESC LIMIT ?",
            (limit,)))
        stats = {r["status"]: r["n"] for r in con.execute("SELECT status, COUNT(*) AS n FROM chess_games GROUP BY status")}
        by_level = db.rows(con.execute(
            """SELECT level, SUM(status = 'won') AS won, SUM(status = 'lost') AS lost, SUM(status = 'draw') AS draw
               FROM chess_games WHERE status IN ('won','lost','draw') GROUP BY level ORDER BY level"""))
    return {"games": items, "stats": stats, "by_level": by_level}


@router.post("/games")
def create(data: dict = Body(...)):
    color = data.get("player_color", "w")
    if color not in ("w", "b"):
        raise HTTPException(400, "color inválido")
    level = max(1, min(10, int(data.get("level", 4))))
    base = max(0, int(data.get("time_base", 0)))
    inc = max(0, int(data.get("time_inc", 0)))
    clock = base * 1000 if base else None
    ts = db.now()
    with db.tx() as con:
        # Una sola partida en curso: la anterior queda abandonada.
        con.execute("UPDATE chess_games SET status = 'abandoned', reason = 'nueva partida', finished_at = ?, updated_at = ? "
                    "WHERE status = 'playing' AND moves = 0", (ts, ts))
        cur = con.execute(
            "INSERT INTO chess_games(player_color, level, time_base, time_inc, clock_w, clock_b, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?)", (color, level, base, inc, clock, clock, ts, ts))
        return _game(con, cur.lastrowid)


@router.get("/games/{gid}")
def get(gid: int):
    with db.tx() as con:
        return _game(con, gid)


@router.patch("/games/{gid}")
def update(gid: int, data: dict = Body(...)):
    fields = {k: data[k] for k in FIELDS if k in data}
    if "status" in fields and fields["status"] not in STATUSES:
        raise HTTPException(400, "estado inválido")
    with db.tx() as con:
        g = _game(con, gid)
        if fields.get("status", "playing") != "playing" and g["status"] == "playing":
            fields["finished_at"] = db.now()
        if fields:
            fields["updated_at"] = db.now()
            con.execute(f"UPDATE chess_games SET {','.join(f'{k} = ?' for k in fields)} WHERE id = ?", [*fields.values(), gid])
        return _game(con, gid)


@router.delete("/games/{gid}")
def delete(gid: int):
    with db.tx() as con:
        con.execute("DELETE FROM chess_games WHERE id = ?", (gid,))
    return {"ok": True}


@router.get("/games/{gid}/pgn", response_class=PlainTextResponse)
def pgn(gid: int):
    with db.tx() as con:
        g = _game(con, gid)
    return PlainTextResponse(g["pgn"] or "", media_type="application/x-chess-pgn; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="nexo-partida-{gid}.pgn"'})


def summary(con) -> dict:
    stats = {r["status"]: r["n"] for r in con.execute("SELECT status, COUNT(*) AS n FROM chess_games GROUP BY status")}
    playing = db.row(con.execute("SELECT * FROM chess_games WHERE status = 'playing' ORDER BY updated_at DESC LIMIT 1").fetchone())
    return {"stats": stats, "playing": playing}


__all__ = ["router", "init", "summary"]
