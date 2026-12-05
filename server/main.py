"""omok-web AI 서버 (localhost 전용). omok-ai 서브모듈의 engine.AI / Game 을 그대로 쓴다.

판 상태는 서버가 들고 있지 않는다. 요청마다 수순 전체(moves)를 받아 다시 둬 본 뒤 AI 의 다음 수를 고른다.

POST /api/move  {"moves": [수 인덱스 (y * 15 + x), ...]}   → 한 줄에 JSON 하나씩 (NDJSON) 스트림
    {"type": "eval", "black": 0.52}                  생각을 시작하기 전, 모델 value head 가 본 흑 승률
    {"type": "progress", "visits": {"112": 34, ...}} 탐색 중 0.1초마다, 수 → 방문 횟수 (지금 고민하는 칸)
    {"type": "done", "move": 112, "black": 0.61, "ai": 0.61, "proven": 0, "reason": "...", "winner": null}
        black: 흑 승률, ai: AI 승률, proven: 1 = AI 승리 확정 / -1 = AI 패배 확정 / 0 = 미확정
        winner: AI 의 수까지 둔 뒤의 결과 (1 흑 / -1 백 / 0 무승부 / null 진행 중)
    {"type": "error", "message": "..."}
GET  /api/info   모델 이름 / 장치 / 설정

실행 (server 폴더에서)
    uv run uvicorn main:app --host 127.0.0.1 --port 8010

환경 변수
    OMOK_MODEL_DIR     export 폴더 (model_structure.json 이 있는 폴더) 또는 그런 폴더들이 든 폴더
    OMOK_THINK_TIME    한 수 탐색 시간 (초, 기본 1.0)
    OMOK_TEMPERATURE   랜덤성 (기본 0.7, 0 = 항상 1순위)
"""
from __future__ import annotations

import json
import os
import queue
import sys
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent
TRAIN = ROOT.parent / "omok-ai" / "train"
sys.path.insert(0, str(TRAIN))

from engine import AI, BLACK, EMPTY, Game, N  # noqa: E402  (omok-ai/train/engine.py)

THINK_TIME = float(os.environ.get("OMOK_THINK_TIME", "1.0"))
TEMPERATURE = float(os.environ.get("OMOK_TEMPERATURE", "0.7"))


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


ai: AI | None = None
lock = threading.Lock()  # 모델/탐색은 한 번에 한 요청만


@asynccontextmanager
async def lifespan(app: FastAPI):
    global ai
    ai = AI(find_model_dir())
    ai.think_time, ai.temperature = THINK_TIME, TEMPERATURE
    print(f"model: {ai.name} ({ai.device.type}), mcts: {ai.use_mcts}, think {THINK_TIME}s, temperature {TEMPERATURE}")
    yield


app = FastAPI(lifespan=lifespan)


class MoveRequest(BaseModel):
    moves: list[int]


def replay(moves: list[int]) -> Game:
    """수순을 처음부터 다시 두면서 검증한다 (범위 / 빈칸 / 흑 금수 / 끝난 판)"""
    game = Game()
    for k, p in enumerate(moves):
        if not 0 <= p < N * N or game.board[p] != EMPTY:
            raise HTTPException(400, f"{k + 1}번째 수가 잘못되었습니다")
        if game.winner is not None:
            raise HTTPException(400, "이미 끝난 대국입니다")
        if game.to_move == BLACK and game.is_forbidden(p):
            raise HTTPException(400, f"{k + 1}번째 수는 흑 금수입니다")
        game.play(p)
    if game.winner is not None:
        raise HTTPException(400, "이미 끝난 대국입니다")
    return game


def black_rate(rate: float, side: int) -> float:
    """side 쪽 승률 → 흑 승률"""
    return rate if side == BLACK else 1.0 - rate


def think(game: Game):
    """AI 의 수를 고르면서 중간 상태를 NDJSON 으로 흘려보낸다"""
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
        except Exception as e:  # 스트림 도중이라 HTTP 상태로는 못 알린다
            events.put({"type": "error", "message": f"{type(e).__name__}: {e}"})
        finally:
            events.put(None)

    threading.Thread(target=work, daemon=True).start()
    while (event := events.get()) is not None:
        yield json.dumps(event, ensure_ascii=False) + "\n"


@app.post("/api/move")
def move(req: MoveRequest) -> StreamingResponse:
    return StreamingResponse(think(replay(req.moves)), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/info")
def info() -> dict:
    return {"model": ai.name, "device": ai.device.type, "mcts": ai.use_mcts,
            "think_time": ai.think_time, "temperature": ai.temperature}


# 화면 (web 폴더에서 npm run build 한 결과). 있으면 같은 포트로 같이 내보낸다 — 서빙할 때는 이 서버 하나만 띄운다.
# 없으면 API 만 (개발할 때는 vite 가 화면을 띄우고 /api 를 이 서버로 넘긴다). /api 보다 뒤에 붙여야 한다.
DIST = ROOT.parent / "web" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
