"""omok-web AI 서버 (localhost 전용). omok-ai 서브모듈의 engine.AI / Game 을 그대로 쓴다.

판 상태는 서버가 들고 있지 않는다. 요청마다 수순 전체(moves)를 받아 다시 둬 본 뒤 AI 의 다음 수를 고른다.

POST /api/move  {"moves": [수 인덱스 (y * 15 + x), ...], "session": "..."}   → 한 줄에 JSON 하나씩 (NDJSON) 스트림
    상대할 모델과 난이도는 세션에 적힌 것을 쓴다.
    session 은 없어도 된다 (없으면 기록을 안 하고, 첫 번째 모델이 탐색 없는 lowest 로 둔다 — 비싼 탐색은 세션이 있는 판만)
    탐색을 기다리는 요청이 OMOK_MAX_PENDING (기본 8) 개를 넘으면 503 (Retry-After: 2). 클라이언트가 끊으면 탐색을 멈춘다
    {"type": "eval", "black": 0.52}                  생각을 시작하기 전, 모델 value head 가 본 흑 승률
    {"type": "progress", "visits": {"112": 34, ...}} 탐색 중 0.1초마다, 수 → 방문 횟수 (지금 고민하는 칸)
    {"type": "done", "move": 112, "black": 0.61, "ai": 0.61, "proven": 0, "reason": "...", "winner": null}
        black: 흑 승률, ai: AI 승률, proven: 1 = AI 승리 확정 / -1 = AI 패배 확정 / 0 = 미확정
        winner: AI 의 수까지 둔 뒤의 결과 (1 흑 / -1 백 / 0 무승부 / null 진행 중)
    {"type": "error", "message": "..."}
GET  /api/info   모델 이름들 / 난이도 / 장치 / 설정

모델과 난이도
모델은 여러 개를 올려 둘 수 있고 (pick_model.py), 세션을 발급할 때 그중 하나를 무작위로 뽑아 그 판 내내 상대시킨다.
어느 모델이 뽑혔는지는 화면에 알리지 않고 세션 기록 (model) 에만 남긴다.
난이도는 세션을 발급할 때 화면이 정한다: high / mid / low / lowest (omok-ai/docs/difficulty_levels.md, engine.AI.LEVELS).
판 도중에는 바꿀 수 없다 (세션에 적힌 값만 쓴다).

블라인드. 돌 색과 수순 번호를 가리고 두는 판이다 (가리는 것은 화면이 한다. 서버가 주고받는 내용은 같다).
세션을 발급할 때 blind 로 정하고, 난이도는 VCF 를 끈 두 가지만 된다: lowest / mcts30 (BLIND_LEVELS).
힌트 (그때까지 둔 돌의 색을 내 다음 수 전까지 보여 주기) 는 한 판에 HINTS 번까지이고, 쓴 횟수를 세션에 적는다 (hints).

세션 (판 기록). 화면이 판을 새로 그릴 때마다 (Go → 돌 고르기, 새 판) 세션을 하나 발급받는다 = 세션 하나가 한 판.
대국 자체는 여전히 요청에 실린 수순만으로 진행하고, 서버는 세션별 현재 판을 sqlite 에 적어 두기만 한다.
그래서 기록이 실패하거나 세션이 없어도 대국은 그대로 된다.
POST /api/session        {"human": 1 | -1, "level": "high", "blind": false, "player": "..."}  → {"session": "...", "level": "high", "blind": false}
                         사람의 돌 색 (1 흑 / -1 백), 난이도 (없으면 high), 블라인드 여부 (없으면 false),
                         플레이어 id (없어도 된다). 화면이 브라우저마다 하나씩 무작위로 만들어 저장해 둔 값이다.
                         로그인이 아니라 브라우저 단위 구분이라, 브라우저를 바꾸거나 저장 데이터를 지우면 다른 플레이어가 된다
POST /api/session/{id}/hint   → {"hints": 1, "left": 2}             블라인드 판에서 힌트를 한 번 썼다고 적는다 (다 썼으면 409)
PUT  /api/session/{id}   {"moves": [...]}   → {"ok": true}          AI 를 부르지 않고 바뀐 판만 알린다 (사람 수로 끝난 판 / 무르기)
/api/move 에 session 을 실으면 받은 수순과 AI 가 둔 뒤의 수순을 그 세션에 적는다.
AI 가 승리 수순을 확정한 적이 있으면 (done 의 proven = 1) 그것도 세션에 남긴다 (ai_proven).
승패 집계는 뷰 session_results 가 한다: 끝난 판은 그 결과대로, 끝나지 않은 채 SESSION_IDLE_MINUTES 분 동안
바뀌지 않은 판은 ai_proven 이면 AI 승 (진 판을 두다 나감), 아니면 집계에서 뺀다.
무르기로 되돌려 결국 사람이 이긴 판은 사람 승이다 (끝난 결과가 먼저).

실행 (server 폴더에서)
    uv run uvicorn main:app --host 127.0.0.1 --port 8010

환경 변수
    OMOK_MODEL         쓸 모델: export 폴더 이름, 이름의 일부, 또는 경로 (여러 개면 쉼표로). 없으면 저장해 둔 선택 → 가장 최근 것
                       (고르는 방법과 목록은 pick_model.py 참고: uv run python pick_model.py)
    OMOK_MODEL_DIR     모델을 찾을 폴더를 바꾼다 (기본: server/models 등)
    OMOK_THINK_TIME    한 수 탐색 시간 (초, 기본 1.0)
    OMOK_TEMPERATURE   랜덤성 (기본 0.7, 0 = 항상 1순위). 난이도 low / lowest 는 온도 1 로 덮어쓴다
    OMOK_DB            세션 기록 sqlite 파일 (기본 server/data/omok.sqlite3, git 에 올리지 않음)
    OMOK_MAX_PENDING   동시에 받아 둘 /api/move 요청 수 (기본 8). 넘치면 503

밖에 공개할 때 (omo.seungh.com). 이 서버는 인증이 없으므로 요청 횟수 제한과 본문 크기 제한, 보안 헤더는
앞단 (Cloudflare rate limiting, Caddy request_body / header) 이 맡는다. 여기서는 길이 상한 (moves 225개), 대기열 상한, 끊긴 요청 중단만 한다.
"""
from __future__ import annotations

import asyncio
import json
import os
import random
import re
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
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
TRAIN = ROOT.parent / "omok-ai" / "train"
sys.path.insert(0, str(TRAIN))

import pick_model  # noqa: E402
from engine import AI, BLACK, EMPTY, WHITE, Game, N  # noqa: E402  (omok-ai/train/engine.py)

THINK_TIME = float(os.environ.get("OMOK_THINK_TIME", "1.0"))
TEMPERATURE = float(os.environ.get("OMOK_TEMPERATURE", "0.7"))
DB_PATH = Path(os.environ.get("OMOK_DB") or ROOT / "data" / "omok.sqlite3")
# 끝나지 않은 판이 이만큼 (분) 바뀌지 않으면 두다 나간 것으로 본다 (탭을 닫으면 서버에는 아무 신호도 오지 않는다)
SESSION_IDLE_MINUTES = 30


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
                model      TEXT NOT NULL,               -- 상대한 모델 (export 폴더 이름). 세션을 발급할 때 무작위로 뽑은 것
                level      TEXT NOT NULL DEFAULT 'high',-- 난이도: high / mid / low / lowest / mcts30 (engine.AI.LEVELS)
                blind      INTEGER NOT NULL DEFAULT 0,  -- 1 = 블라인드 (돌 색 / 수순 번호를 가리고 둔 판)
                hints      INTEGER NOT NULL DEFAULT 0,  -- 블라인드 판에서 쓴 힌트 횟수 (HINTS 까지)
                player     TEXT,                        -- 플레이어 id (브라우저마다 하나, 화면이 만든 무작위 값). 모르면 NULL
                human      INTEGER NOT NULL,            -- 사람의 돌 색: 1 흑 / -1 백
                moves      TEXT NOT NULL DEFAULT '[]',  -- 현재 수순 (JSON 배열, 인덱스 = y * 15 + x, 흑부터 번갈아)
                n_moves    INTEGER NOT NULL DEFAULT 0,  -- 현재 수순의 길이
                winner     INTEGER,                     -- 1 흑 / -1 백 / 0 무승부 / NULL 진행 중 (또는 두다가 나감)
                undos      INTEGER NOT NULL DEFAULT 0,  -- 무르기 횟수
                ai_proven  INTEGER NOT NULL DEFAULT 0   -- AI 가 승리 수순을 확정한 적이 한 번이라도 있으면 1 (무르기로 되돌려도 남는다)
            )""")
        columns = {row[1] for row in con.execute("PRAGMA table_info(sessions)")}  # 예전에 만든 파일이면 열을 보탠다
        if "ai_proven" not in columns:
            con.execute("ALTER TABLE sessions ADD COLUMN ai_proven INTEGER NOT NULL DEFAULT 0")
        if "level" not in columns:  # 난이도가 생기기 전의 판은 high 와 같은 동작이었다
            con.execute("ALTER TABLE sessions ADD COLUMN level TEXT NOT NULL DEFAULT 'high'")
        if "blind" not in columns:
            con.execute("ALTER TABLE sessions ADD COLUMN blind INTEGER NOT NULL DEFAULT 0")
        if "hints" not in columns:
            con.execute("ALTER TABLE sessions ADD COLUMN hints INTEGER NOT NULL DEFAULT 0")
        if "player" not in columns:
            con.execute("ALTER TABLE sessions ADD COLUMN player TEXT")
        con.execute("CREATE INDEX IF NOT EXISTS sessions_player ON sessions (player)")  # 플레이어별로 판을 모아 볼 때
        # 승패 집계 규칙. 사실(sessions)만 저장하고 판정은 여기서 하므로, 규칙을 바꿔도 지난 판을 다시 집계할 수 있다.
        # 서버를 띄울 때마다 다시 만든다 (규칙이나 SESSION_IDLE_MINUTES 를 고치면 반영되게)
        idle = f"updated_at < strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now', '-{SESSION_IDLE_MINUTES} minutes')"
        con.execute("DROP VIEW IF EXISTS session_results")
        con.execute(f"""
            CREATE VIEW session_results AS
            SELECT *,
                   CASE WHEN winner = human THEN 'human'              -- 사람 승 (무르기를 썼어도)
                        WHEN winner = -human THEN 'ai'                -- AI 승
                        WHEN winner = 0 THEN 'draw'
                        WHEN ai_proven AND {idle} THEN 'ai'           -- 진 판을 두다 나감
                   END AS result,                                     -- NULL = 진행 중이거나 집계에서 빼는 판
                   (winner IS NULL AND ai_proven AND {idle}) AS forfeit  -- 1 = 위의 '두다 나감' 으로 AI 승이 된 판
            FROM sessions""")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save_state(session: str | None, game: Game, ai_proven: bool = False) -> bool:
    """세션의 현재 판을 적는다. 반환: 적었는지 (세션이 없거나 모르는 세션이면 False).
    기록 때문에 대국이 멈추면 안 되므로 sqlite 오류는 출력만 하고 넘어간다.
    수순이 전보다 짧아졌으면 무르기로 센다. ai_proven: 이번에 AI 가 승리 수순을 확정했는지 (한 번 켜지면 꺼지지 않는다)"""
    if not session:
        return False
    try:
        with db() as con:
            n = len(game.moves)
            cur = con.execute(
                "UPDATE sessions SET undos = undos + (n_moves > ?), moves = ?, n_moves = ?, winner = ?, updated_at = ?, "
                "ai_proven = max(ai_proven, ?) WHERE id = ?",
                (n, json.dumps(game.moves), n, game.winner, now(), int(ai_proven), session))
            return cur.rowcount > 0
    except sqlite3.Error as e:
        print(f"세션 기록 실패 ({session}): {type(e).__name__}: {e}")
        return False


ais: dict[str, AI] = {}  # 모델 이름 → AI. 세션마다 이 중 하나를 뽑는다
base: dict[str, dict] = {}  # 모델 이름 → 난이도를 걸기 전의 설정값 (난이도가 건드리는 항목만)
lock = threading.Lock()  # 모델/탐색은 한 번에 한 요청만
# 탐색을 기다릴 수 있는 요청 수 (지금 두는 것 포함). 넘치면 503 으로 바로 거절한다 — 밖에 공개된 서버라
# /api/move 를 쏟아부어 다른 사람의 수까지 멈추게 하거나 요청 스레드를 다 잡아먹는 것을 막는다
MAX_PENDING = int(os.environ.get("OMOK_MAX_PENDING", "8"))
pending = threading.BoundedSemaphore(MAX_PENDING)
DEFAULT_LEVEL = "high"
NO_SESSION_LEVEL = "lowest"  # 세션 없는 /api/move 의 난이도. 비싼 탐색은 세션을 발급받은 판에서만 (세션 발급은 rate limit 에 걸린다)
BLIND_LEVELS = ("lowest", "mcts30")  # 블라인드 판의 난이도: 둘 다 VCF 를 끈다 (5목 완성 / 상대 사 막기만 남는다)
NORMAL_LEVELS = tuple(level for level in AI.LEVELS if level != "mcts30")  # 블라인드가 아닌 판의 난이도
PLAYER_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")  # 플레이어 id 의 모양 (화면이 만드는 것은 UUID)
HINTS = 3  # 블라인드 한 판에 쓸 수 있는 힌트 횟수
LEVEL_KEYS = sorted({key for settings in AI.LEVELS.values() for key in settings})


def pick_ai(session: str | None) -> tuple[AI, str]:
    """이 요청에서 둘 AI 와 난이도. 세션에 적힌 모델 / 난이도를 쓴다 (판 도중에 바뀌지 않게).
    세션이 없거나 모르는 세션이면 첫 번째 모델과 NO_SESSION_LEVEL (탐색 없음)"""
    if session:
        try:
            with db() as con:
                row = con.execute("SELECT model, level FROM sessions WHERE id = ?", (session,)).fetchone()
        except sqlite3.Error as e:
            print(f"세션 읽기 실패 ({session}): {type(e).__name__}: {e}")
            row = None
        # 서버를 다시 띄우며 모델을 바꿨으면 그 세션의 모델이 없을 수 있다
        if row and row[0] in ais and row[1] in AI.LEVELS:
            return ais[row[0]], row[1]
    return next(iter(ais.values())), NO_SESSION_LEVEL


def apply_level(ai: AI, level: str) -> None:
    """난이도를 건다. AI.set_level 은 새로 만든 AI 에 한 번 거는 것이 전제라 (적힌 항목만 덮어쓴다),
    AI 하나를 여러 난이도로 돌려 쓰려면 먼저 기본값으로 되돌려야 한다. lock 을 잡은 채로 부른다"""
    for key, value in base[ai.name].items():
        setattr(ai, key, value)
    ai.set_level(level)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    model_dirs, why = pick_model.choose()
    for model_dir in model_dirs:
        ai = AI(model_dir)
        ai.think_time, ai.temperature = THINK_TIME, TEMPERATURE
        ais[ai.name] = ai
        base[ai.name] = {key: getattr(ai, key) for key in LEVEL_KEYS}
        print(f"model: {ai.name} ({why}, {ai.device.type}), mcts: {ai.use_mcts}")
    print(f"models: {len(ais)} (세션마다 무작위), think {THINK_TIME}s, temperature {TEMPERATURE}, levels: {', '.join(AI.LEVELS)}")
    yield


# 밖에 공개되는 서버라 FastAPI 가 기본으로 여는 API 문서 (/docs, /redoc, /openapi.json) 는 끈다
app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


class MoveRequest(BaseModel):
    moves: list[int] = Field(max_length=N * N)  # 판은 225칸. 더 긴 배열은 파싱 단계에서 422 로 자른다
    session: str | None = Field(default=None, max_length=64)
    level: str | None = Field(default=None, max_length=16)  # 예전 화면이 보내던 값. 지금은 보지 않는다 (세션의 난이도만 쓴다)


class SessionRequest(BaseModel):
    human: int
    level: str = DEFAULT_LEVEL
    blind: bool = False
    player: str | None = None


class SyncRequest(BaseModel):
    moves: list[int] = Field(max_length=N * N)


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


class Cancelled(Exception):
    """클라이언트가 응답을 기다리지 않고 끊었다. 탐색 중이면 progress 콜백에서 던져 탐색을 중단한다"""


def think(game: Game, ai: AI, level: str, session: str | None = None):
    """ai 가 level 난이도로 수를 고르는 작업 스레드를 바로 띄우고, 중간 상태를 NDJSON 으로 흘려보내는 async 제너레이터를 돌려준다.
    session 이 있으면 AI 가 둔 뒤의 판을 적는다. 이벤트 루프 안에서 (async 엔드포인트에서) 불러야 한다.
    pending 슬롯 하나를 쥔 채 불린다. 슬롯은 작업 스레드가 끝나며 놓는다 — 스레드를 여기서 바로 띄우므로
    제너레이터가 한 번도 읽히지 않고 버려져도 (응답 시작 전에 끊김) 슬롯이 새지 않는다.
    클라이언트가 끊으면 (제너레이터가 닫히면) 작업 스레드에 알려 탐색을 멈춘다 — 끊고 다시 보내는 요청으로 CPU 를 태우지 못하게"""
    loop = asyncio.get_running_loop()
    events: asyncio.Queue = asyncio.Queue()
    cancelled = threading.Event()

    def emit(event: dict | None) -> None:
        loop.call_soon_threadsafe(events.put_nowait, event)

    def progress(visits: dict) -> None:
        if cancelled.is_set():
            raise Cancelled()
        emit({"type": "progress", "visits": visits})

    def work() -> None:
        try:
            with lock:
                if cancelled.is_set():  # 기다리는 동안 끊었으면 탐색을 시작하지 않는다
                    raise Cancelled()
                me = game.to_move
                apply_level(ai, level)
                if game.moves:
                    value = ai.evaluate(game)[1]
                    if value is not None:
                        emit({"type": "eval", "black": black_rate(value, me)})
                ai.on_progress = progress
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
                emit({"type": "done", "move": move, "black": black_rate(rate, me), "ai": rate,
                      "proven": proven, "reason": reason, "winner": game.winner})
                save_state(session, game, ai_proven=proven == 1)
        except Cancelled:
            pass
        except Exception as e:  # 스트림 도중이라 HTTP 상태로는 못 알린다. 자세한 내용은 밖에 내보내지 않고 로그에만
            print(f"AI 오류 ({session}): {type(e).__name__}: {e}")
            emit({"type": "error", "message": f"AI 오류 ({type(e).__name__})"})
        finally:
            pending.release()
            emit(None)

    async def drain():
        try:
            while (event := await events.get()) is not None:
                yield json.dumps(event, ensure_ascii=False) + "\n"
        finally:
            cancelled.set()  # 다 보냈으면 아무 일도 없고, 중간에 끊겼으면 작업 스레드가 다음 progress 에서 멈춘다

    threading.Thread(target=work, daemon=True).start()
    return drain()


@app.post("/api/move")
async def move(req: MoveRequest) -> StreamingResponse:
    game = replay(req.moves)
    if not pending.acquire(blocking=False):
        raise HTTPException(503, "AI 가 바쁩니다. 잠시 뒤 다시 시도해 주세요", headers={"Retry-After": "2"})
    try:
        await asyncio.to_thread(save_state, req.session, game)  # 사람이 방금 둔 수까지 (sqlite 는 루프 밖에서)
        ai, level = await asyncio.to_thread(pick_ai, req.session)
        stream = think(game, ai, level, req.session)  # 여기서부터는 작업 스레드가 슬롯을 책임진다
    except BaseException:
        pending.release()
        raise
    return StreamingResponse(stream, media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/session")
def new_session(req: SessionRequest) -> dict:
    """새 판의 세션을 발급한다 (화면이 판을 그릴 때 한 번). 상대할 모델을 여기서 무작위로 뽑아 난이도와 함께 적는다"""
    if req.human not in (BLACK, WHITE):
        raise HTTPException(400, "human 은 1 (흑) 또는 -1 (백) 입니다")
    levels = BLIND_LEVELS if req.blind else NORMAL_LEVELS
    if req.level not in levels:
        raise HTTPException(400, f"level 은 {' / '.join(levels)} 중 하나입니다")
    player = req.player or None
    if player and not PLAYER_ID.fullmatch(player):
        raise HTTPException(400, "player 는 영문 / 숫자 / - / _ 8 ~ 64 자입니다")
    session, t = secrets.token_urlsafe(16), now()
    model = random.choice(list(ais))
    with db() as con:
        con.execute("INSERT INTO sessions (id, created_at, updated_at, model, level, blind, player, human) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (session, t, t, model, req.level, int(req.blind), player, req.human))
    return {"session": session, "level": req.level, "blind": req.blind}  # 어느 모델인지는 알리지 않는다


@app.post("/api/session/{session}/hint")
def use_hint(session: str) -> dict:
    """블라인드 판에서 힌트를 한 번 썼다고 적는다. 색을 보여 주는 것은 화면이 한다 (수순은 화면이 이미 알고 있다)"""
    with db() as con:
        cur = con.execute("UPDATE sessions SET hints = hints + 1 WHERE id = ? AND blind AND hints < ?", (session, HINTS))
        row = con.execute("SELECT blind, hints FROM sessions WHERE id = ?", (session,)).fetchone()
    if row is None:
        raise HTTPException(404, "없는 세션입니다")
    if not cur.rowcount:
        raise HTTPException(409, "힌트를 다 썼습니다" if row[0] else "블라인드 판이 아닙니다")
    return {"hints": row[1], "left": HINTS - row[1]}


@app.put("/api/session/{session}")
def sync_session(session: str, req: SyncRequest) -> dict:
    """AI 를 부르지 않는 변화 (사람 수로 끝난 판, 무르기) 를 세션에 적는다"""
    if not save_state(session, replay(req.moves, finished_ok=True)):
        raise HTTPException(404, "없는 세션입니다")
    return {"ok": True}


@app.get("/api/info")
def info() -> dict:
    ai = next(iter(ais.values()))
    return {"models": list(ais), "levels": list(NORMAL_LEVELS), "blind_levels": list(BLIND_LEVELS), "hints": HINTS,
            "device": ai.device.type,
            "think_time": THINK_TIME, "temperature": TEMPERATURE}


# 화면 (web 폴더에서 npm run build 한 결과). 있으면 같은 포트로 같이 내보낸다 — 서빙할 때는 이 서버 하나만 띄운다.
# 없으면 API 만 (개발할 때는 vite 가 화면을 띄우고 /api 를 이 서버로 넘긴다). /api 보다 뒤에 붙여야 한다.
DIST = ROOT.parent / "web" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
