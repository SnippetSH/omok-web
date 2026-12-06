"""세션 (판 하나) 기록. sqlite 에 판의 사실만 적고, 종료 / 승패 판정은 뷰 session_results 가 읽을 때 계산한다."""
from __future__ import annotations

import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass, fields
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException

from omok_engine import ROOT, Game, turn_after

DB_PATH = Path(os.environ.get("OMOK_DB") or ROOT / "data" / "omok.sqlite3")
# 끝나지 않은 판이 이만큼 (분) 그대로면 종료된 판 (expired). 정상 입력이 오면 다시 진행 중이 된다
SESSION_EXPIRE_MINUTES = 10
# 끝나지 않은 판이 이만큼 (분) 그대로면 두다 나간 것으로 보고 집계한다 (ai_proven 이면 AI 승)
SESSION_IDLE_MINUTES = 30


def stale_sql(minutes: int) -> str:
    """updated_at 이 minutes 분보다 오래됐다는 SQL 조건."""
    return f"updated_at < strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now', '-{int(minutes)} minutes')"


EXPIRED_SQL = f"(winner IS NULL AND {stale_sql(SESSION_EXPIRE_MINUTES)})"


@contextmanager
def db():
    """요청마다 새로 여는 sqlite 연결. 블록이 끝나면 commit, 오류면 rollback."""
    con = sqlite3.connect(DB_PATH, timeout=5)
    try:
        with con:
            yield con
    finally:
        con.close()


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with db() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id         TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,               -- UTC
                updated_at TEXT NOT NULL,               -- 마지막으로 판이 바뀐 시각 (UTC)
                model      TEXT NOT NULL,               -- 상대한 모델 (export 폴더 이름)
                level      TEXT NOT NULL DEFAULT 'high',-- 난이도 (engine.AI.LEVELS)
                blind      INTEGER NOT NULL DEFAULT 0,  -- 1 = 블라인드
                hints      INTEGER NOT NULL DEFAULT 0,  -- 쓴 힌트 횟수
                player     TEXT,                        -- 플레이어 id (브라우저마다 하나). 모르면 NULL
                human      INTEGER NOT NULL,            -- 사람의 돌 색: 1 흑 / -1 백
                moves      TEXT NOT NULL DEFAULT '[]',  -- 현재 수순 (JSON, 인덱스 = y * 15 + x)
                n_moves    INTEGER NOT NULL DEFAULT 0,
                winner     INTEGER,                     -- 1 흑 / -1 백 / 0 무승부 / NULL 진행 중
                undos      INTEGER NOT NULL DEFAULT 0,  -- 무르기 횟수
                ai_proven  INTEGER NOT NULL DEFAULT 0,  -- AI 가 승리 수순을 확정한 적이 있으면 1
                resumes    INTEGER NOT NULL DEFAULT 0   -- 종료된 판이 다시 이어진 횟수
            )""")
        columns = {row[1] for row in con.execute("PRAGMA table_info(sessions)")}  # 예전 파일이면 열을 보탠다
        for name, ddl in [("ai_proven", "INTEGER NOT NULL DEFAULT 0"), ("level", "TEXT NOT NULL DEFAULT 'high'"),
                          ("blind", "INTEGER NOT NULL DEFAULT 0"), ("hints", "INTEGER NOT NULL DEFAULT 0"),
                          ("player", "TEXT"), ("resumes", "INTEGER NOT NULL DEFAULT 0")]:
            if name not in columns:
                con.execute(f"ALTER TABLE sessions ADD COLUMN {name} {ddl}")
        con.execute("CREATE INDEX IF NOT EXISTS sessions_player ON sessions (player)")
        # 판정 규칙은 뷰로 두고 서버를 띄울 때마다 다시 만든다. 규칙을 바꾸면 지난 판도 다시 집계된다
        idle = stale_sql(SESSION_IDLE_MINUTES)
        con.execute("DROP VIEW IF EXISTS session_results")
        con.execute(f"""
            CREATE VIEW session_results AS
            SELECT *,
                   CASE WHEN winner = human THEN 'human'
                        WHEN winner = -human THEN 'ai'
                        WHEN winner = 0 THEN 'draw'
                        WHEN ai_proven AND {idle} THEN 'ai'           -- 진 판을 두다 나감
                   END AS result,                                     -- NULL = 진행 중이거나 집계에서 빼는 판
                   (winner IS NULL AND ai_proven AND {idle}) AS forfeit,
                   {EXPIRED_SQL} AS expired
            FROM sessions""")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_session(model: str, level: str, blind: bool, player: str | None, human: int) -> str:
    session, t = secrets.token_urlsafe(16), now()
    with db() as con:
        con.execute("INSERT INTO sessions (id, created_at, updated_at, model, level, blind, player, human) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (session, t, t, model, level, int(blind), player, human))
    return session

@dataclass(frozen=True)
class SessionRow:
    """관리자 페이지에 보여 줄 세션 한 줄 (session_results 뷰에서 읽는다)."""
    id: str
    player: str | None
    model: str
    level: str
    blind: bool
    human: int           # 1 흑 / -1 백
    n_moves: int
    undos: int
    hints: int
    winner: int | None   # 1 흑 / -1 백 / 0 무승부 / None 진행 중
    result: str | None   # human / ai / draw / None (진행 중이거나 집계에서 빼는 판)
    forfeit: bool
    expired: bool
    created_at: str
    updated_at: str


def query_session() -> list[SessionRow]:
    """모든 세션을 최근에 바뀐 순서로."""
    names = [f.name for f in fields(SessionRow)]
    with db() as con:
        rows = con.execute(f"SELECT {', '.join(names)} FROM session_results ORDER BY updated_at DESC").fetchall()
    rows = [dict(zip(names, row)) for row in rows]
    return [SessionRow(**{**row, "blind": bool(row["blind"]), "forfeit": bool(row["forfeit"]),
                          "expired": bool(row["expired"])}) for row in rows]



def session_ai(session: str) -> tuple[str, str] | None:
    """세션에 적힌 (모델, 난이도). 없거나 읽지 못하면 None."""
    try:
        with db() as con:
            return con.execute("SELECT model, level FROM sessions WHERE id = ?", (session,)).fetchone()
    except sqlite3.Error as e:
        print(f"세션 읽기 실패 ({session}): {type(e).__name__}: {e}")
        return None


def add_hint(session: str, limit: int) -> tuple[bool, tuple[int, int] | None]:
    """블라인드 판의 힌트를 limit 까지 하나 센다. 반환: (셌는지, (blind, hints) 또는 없는 세션이면 None)."""
    with db() as con:
        cur = con.execute("UPDATE sessions SET hints = hints + 1 WHERE id = ? AND blind AND hints < ?", (session, limit))
        row = con.execute("SELECT blind, hints FROM sessions WHERE id = ?", (session,)).fetchone()
    return bool(cur.rowcount), row


def check_transition(kind: str, stored: list[int], game: Game, human: int, expired: bool) -> str | None:
    """저장된 수순에서 새 판으로 한 걸음 (사람의 한 수 / 무르기 / AI 의 한 수) 만 가는지 본다. 안 되면 그 이유.
    kind: move (/api/move), sync (PUT /api/session), ai (AI 가 둔 뒤)."""
    moves, n = game.moves, len(stored)
    if kind == "ai":
        return None if moves[:-1] == stored else "AI 가 생각하는 동안 판이 바뀌었습니다"
    placed = len(moves) == n + 1 and moves[:n] == stored and turn_after(n) == human
    if kind == "move":
        if placed:
            return None
        if moves == stored and turn_after(n) == -human:  # AI 차례인 판을 그대로 (백으로 시작한 첫 수)
            return "종료된 판은 돌을 두거나 무르기로만 이어 갈 수 있습니다" if expired else None
    elif kind == "sync":
        if placed and game.winner is not None:
            return None
        if len(moves) < n and moves == stored[:len(moves)] and turn_after(len(moves)) == human:
            return None
    return "이전 판에서 이어지지 않는 수순입니다 (돌 하나 두기 또는 무르기만 됩니다)"


def save_state(session: str | None, game: Game, kind: str, ai_proven: bool = False) -> bool:
    """세션의 판을 game 으로 바꿔 적고, 종료된 판이었으면 resumes 를 센다. 이어지지 않는 판이면 409.
    반환: 적었는지 (세션이 없거나 바뀐 것이 없으면 False). sqlite 오류는 대국을 막지 않게 출력만 한다."""
    if not session:
        return False
    try:
        with db() as con:
            row = con.execute(f"SELECT moves, updated_at, human, {EXPIRED_SQL} FROM sessions WHERE id = ?",
                              (session,)).fetchone()
            if row is None:
                return False
            stored_json, updated_at, human, expired = row
            stored = json.loads(stored_json)
            if why := check_transition(kind, stored, game, human, bool(expired)):
                raise HTTPException(409, why)
            if game.moves == stored:
                return False
            n = len(game.moves)
            # 읽은 뒤 다른 요청이 판을 바꿨으면 0 행이 바뀐다 (같은 세션 동시 요청)
            cur = con.execute(
                "UPDATE sessions SET undos = undos + (n_moves > ?), moves = ?, n_moves = ?, winner = ?, updated_at = ?, "
                "ai_proven = max(ai_proven, ?), resumes = resumes + ? WHERE id = ? AND moves = ? AND updated_at = ?",
                (n, json.dumps(game.moves), n, game.winner, now(), int(ai_proven), int(bool(expired)),
                 session, stored_json, updated_at))
            if not cur.rowcount:
                raise HTTPException(409, "판이 그새 바뀌었습니다. 다시 시도해 주세요")
            return True
    except sqlite3.Error as e:
        print(f"세션 기록 실패 ({session}): {type(e).__name__}: {e}")
        return False
