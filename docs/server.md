# 서버 실행과 설정

AI 서버는 `server/` 의 FastAPI 앱이다. omok-ai 서브모듈의 엔진 (`omok-ai/train/engine.py`) 을 그대로 불러 쓴다.

판 상태는 서버 메모리에 두지 않는다. 요청마다 수순 전체를 받아 처음부터 다시 둬 본 뒤 AI 의 다음 수를 고른다.
sqlite 에는 판 기록만 남긴다 ([sessions.md](sessions.md)).

## 실행

| 명령 (web 폴더에서) | 하는 일 |
|---|---|
| `npm start` | API 서버 (8010) 와 vite 개발 서버 (5173) 를 같이 띄운다. vite 가 `/api` 를 8010 으로 넘긴다 |
| `npm run server` | API 서버만 띄운다. `web/dist` 가 있으면 화면도 같은 포트로 서빙한다 |
| `npm run build` | 화면을 `web/dist` 로 빌드한다 |
| `npm run model -- <이름>` | 쓸 모델을 고른다 (아래 [모델 고르기](#모델-고르기)) |

`server` 폴더에서 직접 띄울 때:

```
uv run uvicorn main:app --host 127.0.0.1 --port 8010
```

- `uv run --project ../server` 는 `server/pyproject.toml` 의 가상환경으로 실행한다는 뜻이다.
- `--app-dir ../server` 는 `server/` 를 `sys.path` 에 넣는다. 그래야 `main`, `sessions` 같은 모듈을 찾는다.
- 빌드한 화면 (`web/dist`) 은 서버가 **시작될 때** 있어야 마운트된다. 서버를 띄운 뒤 빌드했으면 다시 띄운다.

## 환경 변수

| 변수 | 기본값 | 뜻 |
|---|---|---|
| `OMOK_MODEL` | 저장해 둔 선택 → 가장 최근 것 | 쓸 모델. export 폴더 이름, 이름의 일부, 또는 경로. 여러 개면 쉼표로 나눈다 |
| `OMOK_MODEL_DIR` | `server/models` 등 | 모델을 찾을 폴더. 주면 기본 위치 대신 이 폴더만 본다 |
| `OMOK_THINK_TIME` | `1.0` | 한 수 탐색 시간 (초) |
| `OMOK_TEMPERATURE` | `0.7` | 수 선택의 랜덤성. 0 이면 항상 1순위. 난이도 `low` / `lowest` 는 1 로 덮어쓴다 |
| `OMOK_DB` | `server/data/omok.sqlite3` | 세션 기록 sqlite 파일 (git 에 올리지 않는다) |
| `OMOK_MAX_PENDING` | `8` | 동시에 받아 둘 `/api/move` 요청 수 (지금 두는 것 포함). 넘치면 503 |
| `OMOK_API_PORT` | `8010` | vite 가 `/api` 를 넘길 포트 (`web/vite.config.ts`) |
| `OMOK_WEB_PORT` | `5173` | vite 개발 서버 포트 (`web/vite.config.ts`) |

`OMOK_API_PORT` / `OMOK_WEB_PORT` 는 이미 떠 있는 서버 옆에 개발용을 하나 더 띄울 때 쓴다 (`.claude/launch.json` 의 `omok-web-dev`).
이때 API 서버의 `--port` 와 `OMOK_DB` 도 같이 바꿔야 기록이 섞이지 않는다.

## 모델 고르기

모델은 omok-ai 에서 내보낸 export 폴더 (`model_structure.json` + `model_weights.pt`) 이고, 폴더 이름이 모델 이름이다.

찾는 곳 (앞에서부터): `server/models` → `omok-ai/train/models` → 옆 폴더의 `Omok/train/models`.
`OMOK_MODEL_DIR` 를 주면 그 폴더만 본다.

고르는 순서:

1. 환경 변수 `OMOK_MODEL`
2. 저장해 둔 선택 (`server/data/model.txt`, 한 줄에 하나)
3. 이름순으로 가장 뒤의 것 (이름이 날짜로 시작하므로 가장 최근 것)

여러 개를 고르면 서버가 전부 올려 두고, 세션 (한 판) 마다 그중 하나를 무작위로 뽑는다.
어느 모델이 뽑혔는지는 화면에 알리지 않고 세션 기록 (`model`) 에만 남긴다.

```
uv run python pick_model.py              목록 (* = 지금 띄우면 쓸 모델)
uv run python pick_model.py ep08         ep08 로 끝나는 모델 하나로 저장
uv run python pick_model.py ep20 ep20_8  두 모델로 저장 (세션마다 무작위)
uv run python pick_model.py latest       저장한 선택을 지운다
```

바꾼 뒤에는 서버를 다시 띄워야 반영된다.

## 코드 구성

| 파일 | 맡은 일 |
|---|---|
| `server/main.py` | FastAPI 앱, 요청 검증, 엔드포인트, 빌드한 화면 서빙 |
| `server/ai_runner.py` | 모델 올리기, 난이도 적용, 대기열 / 락, AI 수 고르기와 스트리밍 (`think`) |
| `server/sessions.py` | sqlite 스키마와 뷰, 세션 읽기 / 쓰기, 수순 전이 검사 |
| `server/omok_engine.py` | omok-ai 엔진 불러오기 (`sys.path` 설정), 수순 검증 (`replay`) |
| `server/pick_model.py` | 모델 찾기 / 고르기 (단독 실행도 된다) |

import 방향은 `main` → `ai_runner` → `sessions` → `omok_engine` 한 방향이다.
`omok_engine.py` 가 `omok-ai/train` 을 `sys.path` 맨 앞에 넣으므로, `server/` 에 새 모듈을 만들 때 그 폴더의 파일 이름
(`engine`, `model`, `search`, `data` 등) 과 겹치지 않게 한다. 겹치면 이쪽 파일이 가려진다.

## 동시성

- 모델과 탐색은 락 하나로 **한 번에 한 요청만** 돈다. 나머지는 기다린다.
- 기다리는 요청이 `OMOK_MAX_PENDING` 을 넘으면 바로 503 (`Retry-After: 2`) 으로 거절한다.
- 클라이언트가 응답 도중에 끊으면 탐색을 멈춘다. 끊고 다시 보내기로 CPU 를 태우지 못하게 한다.

## 밖에 공개할 때

이 서버는 인증이 없다. 요청 횟수 제한, 본문 크기 제한, 보안 헤더는 앞단 (Cloudflare rate limiting, Caddy `request_body` / `header`) 이 맡는다.
서버 자체는 수순 길이 상한 (225), 대기열 상한, 끊긴 요청 중단만 한다.
FastAPI 의 API 문서 (`/docs`, `/redoc`, `/openapi.json`) 는 꺼 두었다.

비싼 탐색은 세션을 발급받은 판에서만 한다. 세션 없는 `/api/move` 는 첫 번째 모델이 탐색 없는 `lowest` 로 둔다
(세션 발급은 앞단의 rate limit 에 걸린다).
