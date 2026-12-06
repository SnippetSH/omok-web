"""omok-ai 서브모듈의 엔진 (omok-ai/train/engine.py) 을 불러오고, 받은 수순을 검증한다."""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "omok-ai" / "train"))

from engine import AI, BLACK, EMPTY, WHITE, Game, N  # noqa: E402

__all__ = ["AI", "BLACK", "EMPTY", "WHITE", "Game", "N", "ROOT", "replay", "turn_after"]


def turn_after(k: int) -> int:
    """수를 k 개 둔 뒤 둘 차례 (흑부터 번갈아)."""
    return BLACK if k % 2 == 0 else WHITE


def replay(moves: list[int], finished_ok: bool = False) -> Game:
    """수순을 처음부터 다시 두며 범위 / 빈칸 / 흑 금수 / 끝난 판을 검증한다. finished_ok 면 마지막 수로 끝난 판도 받는다."""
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
