"""모델을 올리고, 세션에 맞는 AI 로 수를 고르며 중간 상태를 NDJSON 으로 흘려보낸다."""
from __future__ import annotations

import asyncio
import json
import os
import threading

from fastapi import HTTPException

import pick_model
from omok_engine import AI, BLACK, Game
from sessions import save_state, session_ai

THINK_TIME = float(os.environ.get("OMOK_THINK_TIME", "1.0"))
TEMPERATURE = float(os.environ.get("OMOK_TEMPERATURE", "0.7"))
# 탐색을 기다릴 수 있는 요청 수. 넘치면 503 으로 바로 거절해 다른 사람의 수가 막히지 않게 한다
MAX_PENDING = int(os.environ.get("OMOK_MAX_PENDING", "8"))
pending = threading.BoundedSemaphore(MAX_PENDING)
lock = threading.Lock()  # 모델 / 탐색은 한 번에 한 요청만

DEFAULT_LEVEL = "high"
NO_SESSION_LEVEL = "lowest"  # 세션 없는 요청은 탐색 없이 둔다
BLIND_LEVELS = ("lowest", "mcts30")  # 둘 다 VCF 를 끈다
NORMAL_LEVELS = tuple(level for level in AI.LEVELS if level != "mcts30")
LEVEL_KEYS = sorted({key for settings in AI.LEVELS.values() for key in settings})

ais: dict[str, AI] = {}  # 모델 이름 → AI
base: dict[str, dict] = {}  # 모델 이름 → 난이도를 걸기 전의 설정값


def load_models() -> None:
    model_dirs, why = pick_model.choose()
    for model_dir in model_dirs:
        ai = AI(model_dir)
        ai.think_time, ai.temperature = THINK_TIME, TEMPERATURE
        ais[ai.name] = ai
        base[ai.name] = {key: getattr(ai, key) for key in LEVEL_KEYS}
        print(f"model: {ai.name} ({why}, {ai.device.type}), mcts: {ai.use_mcts}")
    print(f"models: {len(ais)} (세션마다 무작위), think {THINK_TIME}s, temperature {TEMPERATURE}, levels: {', '.join(AI.LEVELS)}")


def pick_ai(session: str | None) -> tuple[AI, str]:
    """세션에 적힌 모델 / 난이도. 세션이 없거나 그 모델이 없으면 첫 번째 모델과 NO_SESSION_LEVEL."""
    row = session_ai(session) if session else None
    if row and row[0] in ais and row[1] in AI.LEVELS:
        return ais[row[0]], row[1]
    return next(iter(ais.values())), NO_SESSION_LEVEL


def apply_level(ai: AI, level: str) -> None:
    """기본값으로 되돌린 뒤 난이도를 건다 (AI 하나를 여러 난이도로 돌려 쓰므로). lock 을 잡은 채로 부른다."""
    for key, value in base[ai.name].items():
        setattr(ai, key, value)
    ai.set_level(level)


def black_rate(rate: float, side: int) -> float:
    return rate if side == BLACK else 1.0 - rate


class Cancelled(Exception):
    """클라이언트가 끊어 탐색을 멈춘다."""


def think(game: Game, ai: AI, level: str, session: str | None = None):
    """작업 스레드에서 AI 의 수를 고르고, 그 과정을 NDJSON 으로 흘려보내는 async 제너레이터를 돌려준다.
    pending 슬롯 하나를 쥔 채 불리며, 슬롯은 작업 스레드가 끝날 때 놓는다."""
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
                if cancelled.is_set():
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
                elif reason.startswith("VCF"):      # 강제 승리 수순
                    rate, proven = 1.0, 1
                elif len(game.moves) < 2:           # 빈 판 첫 수
                    rate = 0.5
                else:                               # 확정 수: 둔 뒤의 판을 모델로 평가
                    value = ai.evaluate(game)[1]
                    rate = 0.5 if value is None else 1.0 - value
                emit({"type": "done", "move": move, "black": black_rate(rate, me), "ai": rate,
                      "proven": proven, "reason": reason, "winner": game.winner})
                try:
                    save_state(session, game, "ai", ai_proven=proven == 1)
                except HTTPException as e:  # 응답은 이미 보냈으니 기록만 건너뛴다
                    print(f"세션 기록 건너뜀 ({session}): {e.detail}")
        except Cancelled:
            pass
        except Exception as e:  # 자세한 내용은 로그에만 남긴다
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
            cancelled.set()  # 중간에 끊겼으면 작업 스레드가 다음 progress 에서 멈춘다

    threading.Thread(target=work, daemon=True).start()
    return drain()
