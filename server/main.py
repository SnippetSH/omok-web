"""omok-web AI 서버 (localhost 전용). omok-ai 서브모듈의 engine.AI / Game 을 그대로 쓴다.

판 상태는 서버가 들고 있지 않는다. 요청마다 수순 전체(moves)를 받아 다시 둬 본 뒤 AI 의 다음 수를 고른다.

POST /api/move  {"moves": [수 인덱스 (y * 15 + x), ...], "session": "..."}   → 한 줄에 JSON 하나씩 (NDJSON) 스트림
    session 은 없어도 된다 (없으면 기록만 안 한다)
    {"type": "eval", "black": 0.52}                  생각을 시작하기 전, 모델 value head 가 본 흑 승률
    {"type": "progress", "visits": {"112": 34, ...}} 탐색 중 0.1초마다, 수 → 방문 횟수 (지금 고민하는 칸)
    {"type": "done", "move": 112, "black": 0.61, "ai": 0.61, "proven": 0, "reason": "...", "winner": null}
        black: 흑 승률, ai: AI 승률, proven: 1 = AI 승리 확정 / -1 = AI 패배 확정 / 0 = 미확정
        winner: AI 의 수까지 둔 뒤의 결과 (1 흑 / -1 백 / 0 무승부 / null 진행 중)
    {"type": "error", "message": "..."}
GET  /api/info   모델 이름 / 장치 / 설정

세션 (판 기록). 화면이 판을 새로 그릴 때마다 (Go → 돌 고르기, 새 판) 세션을 하나 발급받는다 = 세션 하나가 한 판.
대국 자체는 여전히 요청에 실린 수순만으로 진행하고, 서버는 세션별 현재 판을 sqlite 에 적어 두기만 한다.
그래서 기록이 실패하거나 세션이 없어도 대국은 그대로 된다.
POST /api/session        {"human": 1 | -1}  → {"session": "..."}    사람의 돌 색 (1 흑 / -1 백)
PUT  /api/session/{id}   {"moves": [...]}   → {"ok": true}          AI 를 부르지 않고 바뀐 판만 알린다 (사람 수로 끝난 판 / 무르기)
/api/move 에 session 을 실으면 받은 수순과 AI 가 둔 뒤의 수순을 그 세션에 적는다.

실행 (server 폴더에서)
    uv run uvicorn main:app --host 127.0.0.1 --port 8010

환경 변수
    OMOK_MODEL_DIR     export 폴더 (model_structure.json 이 있는 폴더) 또는 그런 폴더들이 든 폴더
    OMOK_THINK_TIME    한 수 탐색 시간 (초, 기본 1.0)
    OMOK_TEMPERATURE   랜덤성 (기본 0.7, 0 = 항상 1순위)
    OMOK_DB            세션 기록 sqlite 파일 (기본 server/data/omok.sqlite3, git 에 올리지 않음)
"""
from __future__ import annotations

import json
import os
import queue
import secrets
import sqlite3
import sys
import threading
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent
TRAIN = ROOT.parent / "omok-ai" / "train"
sys.path.insert(0, str(TRAIN))

from engine import AI, BLACK, EMPTY, WHITE, Game, N  # noqa: E402  (omok-ai/train/engine.py)

THINK_TIME = float(os.environ.get("OMOK_THINK_TIME", "1.0"))
TEMPERATURE = float(os.environ.get("OMOK_TEMPERATURE", "0.7"))
DB_PATH = Path(os.environ.get("OMOK_DB") or ROOT / "data" / "omok.sqlite3")


def find_model_dir() -> Path:
    """모델 export 폴더를 찾는다. models/ 는 omok-ai 에서 git 에 올리지 않으므로 서브모듈에는 없다.
    순서: OMOK_MODEL_DIR → server/models → omok-ai/train/models → 옆 폴더의 Omok/train/models (가장 최근 것)"""
    bases = [ROOT / "models", TRAIN / "models", ROOT.parent.parent / "Omok" / "train" / "models"]
    env = os.environ.get("OMOK_MODEL_DIR")
    if env:
        if (Path(env) / "model_structure.json").exists():
            return Path(env)
        bases = [Path(env)]
    for base in bases:
        dirs = sorted(p.parent for p in base.glob("*/model_structure.json"))
        if dirs:
            return dirs[-1]
    sys.exit("모델을 찾지 못했습니다. OMOK_MODEL_DIR 로 export 폴더를 지정하세요: " + ", ".join(map(str, bases)))


@contextmanager
def db():
    """sqlite 연결. 요청마다 새로 연다 (연결 하나를 여러 스레드가 같이 쓸 수 없다). 블록이 끝나면 commit, 오류면 rollback"""
    con = sqlite3.connect(DB_PATH, timeout=5)
    try:
        with con:
            yield con
    finally:
        con.close()


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with db() as con:
        con.execute("PRAGMA journal_mode=WAL")  # 쓰는 중에도 읽을 수 있게 (밖에서 sqlite3 로 들여다볼 때)
        con.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id         TEXT PRIMARY KEY,            -- 세션 = 한 판
                created_at TEXT NOT NULL,               -- UTC
                updated_at TEXT NOT NULL,               -- 마지막으로 판이 바뀐 시각 (UTC)
                model      TEXT NOT NULL,               -- 상대한 모델 (export 폴더 이름)
                human      INTEGER NOT NULL,            -- 사람의 돌 색: 1 흑 / -1 백
                moves      TEXT NOT NULL DEFAULT '[]',  -- 현재 수순 (JSON 배열, 인덱스 = y * 15 + x, 흑부터 번갈아)
                n_moves    INTEGER NOT NULL DEFAULT 0,  -- 현재 수순의 길이
                winner     INTEGER,                     -- 1 흑 / -1 백 / 0 무승부 / NULL 진행 중 (또는 두다가 나감)
                undos      INTEGER NOT NULL DEFAULT 0   -- 무르기 횟수
            )""")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save_state(session: str | None, game: Game) -> bool:
    """세션의 현재 판을 적는다. 반환: 적었는지 (세션이 없거나 모르는 세션이면 False).
    기록 때문에 대국이 멈추면 안 되므로 sqlite 오류는 출력만 하고 넘어간다.
    수순이 전보다 짧아졌으면 무르기로 센다"""
    if not session:
        return False
    try:
        with db() as con:
            n = len(game.moves)
            cur = con.execute(
                "UPDATE sessions SET undos = undos + (n_moves > ?), moves = ?, n_moves = ?, winner = ?, updated_at = ? "
                "WHERE id = ?", (n, json.dumps(game.moves), n, game.winner, now(), session))
            return cur.rowcount > 0
    except sqlite3.Error as e:
        print(f"세션 기록 실패 ({session}): {type(e).__name__}: {e}")
        return False


ai: AI | None = None
lock = threading.Lock()  # 모델/탐색은 한 번에 한 요청만


@asynccontextmanager
async def lifespan(app: FastAPI):
    global ai
    init_db()
    ai = AI(find_model_dir())
    ai.think_time, ai.temperature = THINK_TIME, TEMPERATURE
    print(f"model: {ai.name} ({ai.device.type}), mcts: {ai.use_mcts}, think {THINK_TIME}s, temperature {TEMPERATURE}")
    yield


app = FastAPI(lifespan=lifespan)


class MoveRequest(BaseModel):
    moves: list[int]
    session: str | None = None


class SessionRequest(BaseModel):
    human: int


class SyncRequest(BaseModel):
    moves: list[int]


def replay(moves: list[int], finished_ok: bool = False) -> Game:
    """수순을 처음부터 다시 두면서 검증한다 (범위 / 빈칸 / 흑 금수 / 끝난 판).
    finished_ok: 마지막 수로 끝난 판도 받는다 (기록용. AI 가 둘 판이면 끝나 있으면 안 된다)"""
    game = Game()
    for k, p in enumerate(moves):
        if not 0 <= p < N * N or game.board[p] != EMPTY:
            raise HTTPException(400, f"{k + 1}번째 수가 잘못되었습니다")
        if game.winner is not None:
            raise HTTPException(400, "이미 끝난 대국입니다")
        if game.to_move == BLACK and game.is_forbidden(p):
            raise HTTPException(400, f"{k + 1}번째 수는 흑 금수입니다")
        game.play(p)
    if game.winner is not None and not finished_ok:
        raise HTTPException(400, "이미 끝난 대국입니다")
    return game


def black_rate(rate: float, side: int) -> float:
    """side 쪽 승률 → 흑 승률"""
    return rate if side == BLACK else 1.0 - rate


def think(game: Game, session: str | None = None):
    """AI 의 수를 고르면서 중간 상태를 NDJSON 으로 흘려보낸다. session 이 있으면 AI 가 둔 뒤의 판을 적는다"""
    events: queue.Queue = queue.Queue()

    def work() -> None:
        try:
            with lock:
                me = game.to_move
                if game.moves:
                    value = ai.evaluate(game)[1]
                    if value is not None:
                        events.put({"type": "eval", "black": black_rate(value, me)})
                ai.on_progress = lambda visits: events.put({"type": "progress", "visits": visits})
                try:
                    move = ai.choose(game)
                finally:
                    ai.on_progress = None
                result, reason = ai.last_result, ai.last_reason
                game.play(move)

                proven = 0
                if game.winner == me:
                    rate, proven = 1.0, 1
                elif game.winner == 0:
                    rate = 0.5
                elif result is not None:            # 탐색을 거친 값
                    rate, proven = result.winrate, result.proven or 0
                elif reason.startswith("VCF"):      # 강제 승리 수순을 찾음
                    rate, proven = 1.0, 1
                elif len(game.moves) < 2:           # 빈 판 첫 수
                    rate = 0.5
                else:                               # 확정 수 (상대 사 막기 등): 둔 뒤의 판을 모델로 평가
                    value = ai.evaluate(game)[1]    # 사람 차례 기준
                    rate = 0.5 if value is None else 1.0 - value
                events.put({"type": "done", "move": move, "black": black_rate(rate, me), "ai": rate,
                            "proven": proven, "reason": reason, "winner": game.winner})
                save_state(session, game)
        except Exception as e:  # 스트림 도중이라 HTTP 상태로는 못 알린다
            events.put({"type": "error", "message": f"{type(e).__name__}: {e}"})
        finally:
            events.put(None)

    threading.Thread(target=work, daemon=True).start()
    while (event := events.get()) is not None:
        yield json.dumps(event, ensure_ascii=False) + "\n"


@app.post("/api/move")
def move(req: MoveRequest) -> StreamingResponse:
    game = replay(req.moves)
    save_state(req.session, game)  # 사람이 방금 둔 수까지
    return StreamingResponse(think(game, req.session), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/session")
def new_session(req: SessionRequest) -> dict:
    """새 판의 세션을 발급한다 (화면이 판을 그릴 때 한 번)"""
    if req.human not in (BLACK, WHITE):
        raise HTTPException(400, "human 은 1 (흑) 또는 -1 (백) 입니다")
    session, t = secrets.token_urlsafe(16), now()
    with db() as con:
        con.execute("INSERT INTO sessions (id, created_at, updated_at, model, human) VALUES (?, ?, ?, ?, ?)",
                    (session, t, t, ai.name, req.human))
    return {"session": session}


@app.put("/api/session/{session}")
def sync_session(session: str, req: SyncRequest) -> dict:
    """AI 를 부르지 않는 변화 (사람 수로 끝난 판, 무르기) 를 세션에 적는다"""
    if not save_state(session, replay(req.moves, finished_ok=True)):
        raise HTTPException(404, "없는 세션입니다")
    return {"ok": True}


@app.get("/api/info")
def info() -> dict:
    return {"model": ai.name, "device": ai.device.type, "mcts": ai.use_mcts,
            "think_time": ai.think_time, "temperature": ai.temperature}


# 화면 (web 폴더에서 npm run build 한 결과). 있으면 같은 포트로 같이 내보낸다 — 서빙할 때는 이 서버 하나만 띄운다.
# 없으면 API 만 (개발할 때는 vite 가 화면을 띄우고 /api 를 이 서버로 넘긴다). /api 보다 뒤에 붙여야 한다.
DIST = ROOT.parent / "web" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
