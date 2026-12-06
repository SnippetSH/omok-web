"""omok-web AI 서버. 요청마다 받은 수순을 다시 둬 보고 AI 의 다음 수를 NDJSON 으로 흘려보내며, 판 기록은 sqlite 세션에 남긴다.

실행 (server 폴더에서): uv run uvicorn main:app --host 127.0.0.1 --port 8010
설정 / API / 세션 규칙: docs/server.md, docs/api.md, docs/sessions.md
"""
from __future__ import annotations

import os
import secrets
import asyncio
import random
import re
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Cookie
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pydantic import BaseModel, Field

from ai_runner import (BLIND_LEVELS, DEFAULT_LEVEL, NORMAL_LEVELS, TEMPERATURE, THINK_TIME, ais, load_models, pending,
                       pick_ai, think)
from omok_engine import BLACK, WHITE, N, ROOT, replay
from admin_page import render_admin
from sessions import add_hint, create_session, init_db, query_session, save_state

PLAYER_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")
HINTS = 3  # 블라인드 한 판의 힌트 횟수
OMOK_ADMIN_KEY = os.environ.get("OMOK_ADMIN_KEY", "")
COOKIE_NAME = "omok_query_session"
COOKIE_MAX_AGE = 60 * 60 * 24 * 7

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    load_models()
    yield


# 밖에 공개되는 서버라 API 문서는 끈다
app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


class MoveRequest(BaseModel):
    moves: list[int] = Field(max_length=N * N)
    session: str | None = Field(default=None, max_length=64)
    level: str | None = Field(default=None, max_length=16)  # 예전 화면이 보내던 값. 쓰지 않는다


class SessionRequest(BaseModel):
    human: int
    level: str = DEFAULT_LEVEL
    blind: bool = False
    player: str | None = None


class SyncRequest(BaseModel):
    moves: list[int] = Field(max_length=N * N)


@app.post("/api/move")
async def move(req: MoveRequest) -> StreamingResponse:
    game = replay(req.moves)
    if not pending.acquire(blocking=False):
        raise HTTPException(503, "AI 가 바쁩니다. 잠시 뒤 다시 시도해 주세요", headers={"Retry-After": "2"})
    try:
        await asyncio.to_thread(save_state, req.session, game, "move")  # 이어지지 않는 판이면 409 로 AI 를 부르지 않는다
        ai, level = await asyncio.to_thread(pick_ai, req.session)
        stream = think(game, ai, level, req.session)  # 여기서부터는 작업 스레드가 슬롯을 놓는다
    except BaseException:
        pending.release()
        raise
    return StreamingResponse(stream, media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/session")
def new_session(req: SessionRequest) -> dict:
    """새 판의 세션을 발급하고 상대할 모델을 무작위로 뽑는다 (어느 모델인지는 알리지 않는다)."""
    if req.human not in (BLACK, WHITE):
        raise HTTPException(400, "human 은 1 (흑) 또는 -1 (백) 입니다")
    levels = BLIND_LEVELS if req.blind else NORMAL_LEVELS
    if req.level not in levels:
        raise HTTPException(400, f"level 은 {' / '.join(levels)} 중 하나입니다")
    player = req.player or None
    if player and not PLAYER_ID.fullmatch(player):
        raise HTTPException(400, "player 는 영문 / 숫자 / - / _ 8 ~ 64 자입니다")
    session = create_session(random.choice(list(ais)), req.level, req.blind, player, req.human)
    return {"session": session, "level": req.level, "blind": req.blind}


@app.post("/api/session/{session}/hint")
def use_hint(session: str) -> dict:
    counted, row = add_hint(session, HINTS)
    if row is None:
        raise HTTPException(404, "없는 세션입니다")
    if not counted:
        raise HTTPException(409, "힌트를 다 썼습니다" if row[0] else "블라인드 판이 아닙니다")
    return {"hints": row[1], "left": HINTS - row[1]}


@app.put("/api/session/{session}")
def sync_session(session: str, req: SyncRequest) -> dict:
    """AI 를 부르지 않는 변화 (사람 수로 끝난 판, 무르기) 를 적는다."""
    if not save_state(session, replay(req.moves, finished_ok=True), "sync"):
        raise HTTPException(404, "없는 세션입니다")
    return {"ok": True}


@app.get("/api/info")
def info() -> dict:
    ai = next(iter(ais.values()))
    return {"models": list(ais), "levels": list(NORMAL_LEVELS), "blind_levels": list(BLIND_LEVELS), "hints": HINTS,
            "device": ai.device.type,
            "think_time": THINK_TIME, "temperature": TEMPERATURE}


signer = URLSafeTimedSerializer(OMOK_ADMIN_KEY, salt="omok-admin-key")
def key_ok(can: str) -> bool:
    return secrets.compare_digest(can.encode(), OMOK_ADMIN_KEY.encode())

def token_ok(token: str) -> bool:
    try:
        return signer.loads(token, max_age=COOKIE_MAX_AGE) == "ok"
    except BadSignature:
        return False

if OMOK_ADMIN_KEY:
    @app.get("/query", include_in_schema=False)
    def query(
        key: str | None = None,
        session: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None
    ):
        if key is not None:
            if not key_ok(key):
                raise HTTPException(404)
            
            res = RedirectResponse("/query", status_code=303)
            res.set_cookie(
                COOKIE_NAME, signer.dumps("ok"),
                max_age=COOKIE_MAX_AGE,
                httponly=True,
                secure=True,
                samesite="lax",
                path="/query"
            )
            return res

        if session is None or not token_ok(session):
            raise HTTPException(404)

        return HTMLResponse(render_admin(query_session()), headers={"Cache-Control": "no-store"})


    @app.api_route(
        "/query",
        methods=["POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"],
        include_in_schema=False,
    )
    def query_other_methods():
        raise HTTPException(404) 

    



# npm run build 한 화면이 있으면 같은 포트로 내보낸다. /api 보다 뒤에 붙여야 한다
DIST = ROOT.parent / "web" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
