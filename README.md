# omok-web

[omok-ai](https://github.com/SnippetSH/omok-ai) 엔진과 대국하는 웹 화면. 지금은 localhost 에서만 띄운다.

| 폴더 | 내용 |
|---|---|
| `omok-ai/` | AI 엔진 (git submodule). 규칙 엔진(Rust) + 모델/탐색(Python) |
| `server/` | 로컬 AI 서버 (FastAPI). `omok-ai/train/engine.py` 의 `AI` / `Game` 을 그대로 쓴다 |
| `web/` | 화면 (Vite + React + TypeScript + Tailwind). 금수/승패 판정은 브라우저에서 wasm 으로 한다 |

## 처음 받을 때

```powershell
git clone --recurse-submodules <이 레포 주소>
cd omok-web\web
npm install
```

서버 쪽 Python 환경은 처음 실행할 때 `uv` 가 만든다 (`omok_rules` 를 빌드하므로 Rust 가 필요).

## 실행

```powershell
cd web
npm start
```

AI 서버(127.0.0.1:8010)와 화면(http://localhost:5173)이 같이 뜬다. 따로 띄우려면 `npm run server`, `npm run dev`.

## 모델

모델 가중치는 omok-ai 에서 git 에 올리지 않으므로 서브모듈에는 없다. export 폴더
(`model_structure.json` + `model_weights.pt`)를 `server/models/` 에 넣는다 (git 에 올리지 않음). 폴더 이름이 모델 이름이다.

여러 개가 있으면 고를 수 있다 (web 폴더에서). 바꾼 뒤에는 서버를 다시 띄운다.
둘 이상을 고르면 서버가 전부 올려 두고, 세션 (한 판) 을 발급할 때마다 그중 하나를 무작위로 뽑아 그 판 내내 상대시킨다.
어느 모델이 뽑혔는지는 화면에 보이지 않고 세션 기록에만 남는다.

```sh
npm run model                    # 목록 (* = 서버를 띄우면 쓸 모델)
npm run model -- ep08            # ep08 로 끝나는 모델 하나로 저장
npm run model -- ep20 ep20_8     # 두 모델로 저장 (세션마다 둘 중 하나를 무작위로)
npm run model -- latest          # 저장한 선택을 지운다 (다시 가장 최근 것)
```

고르는 순서: 환경 변수 `OMOK_MODEL` (이름 / 이름의 일부 / 경로, 여러 개면 쉼표로) → 위 명령으로 저장한 선택 → 이름순으로 가장 뒤의 것 (가장 최근).
이름의 일부는 이름이 같은 것 → 그 글자로 끝나는 것 → 그 글자가 든 것 순으로 찾고, 하나로 좁혀져야 한다.
모델을 찾는 곳은 `server/models/` → `omok-ai/train/models/` → 옆 폴더의 `Omok/train/models/` 이고,
`OMOK_MODEL_DIR` 로 바꿀 수 있다 (`server/pick_model.py`).

그 밖의 설정: `OMOK_THINK_TIME` (한 수 탐색 시간, 기본 1.0초), `OMOK_TEMPERATURE` (랜덤성, 기본 0.7).
화면 쪽 설정(로고 글자, 비웃는 이모티콘이 뜨는 승률)은 `web/src/config.ts`.

## 난이도

새 판을 시작할 때 (시작화면의 Go, 대국 화면의 Retry) 돌 색과 함께 고른다. 판 도중에는 바꿀 수 없다.
단계의 내용은 엔진 쪽 설정이다 (`omok-ai/docs/difficulty_levels.md`, `engine.py` 의 `AI.LEVELS`).

| 화면 | 서버 / 엔진 (`level`) | 내용 |
|---|---|---|
| HARD | `high` | 탐색 제한 없음 (`OMOK_THINK_TIME`), VCF 끝까지 |
| NORMAL | `mid` | 탐색 300회, VCF 공격 수 3개까지, 최선과 승률 8%p 안에서 무작위 |
| EASY | `low` | 탐색 50회, VCF 공격 수 2개까지, 온도 1 |
| VERY EASY | `lowest` | 탐색 / VCF 없이 모델 수를 온도 1 로 뽑기 |

화면이 세션을 발급받을 때 `level` 을 보내고, 서버는 그 세션의 수를 둘 때마다 세션에 적힌 난이도를 건다.
화면에 쓰는 이름과 처음 골라져 있는 난이도 (`DEFAULT_LEVEL`) 는 `web/src/config.ts`. 마지막에 고른 난이도는 브라우저가 기억한다.

## 세션 기록

화면이 판을 새로 그릴 때마다 (Go → 돌 고르기, 새 판) 서버에서 세션을 하나 발급받는다 = 세션 하나가 한 판.
서버는 세션별 현재 판 (수순 / 승패 / 무르기 횟수 / 사람의 돌 색 / 그 판에 뽑힌 모델 `model` / 난이도 `level` / AI 가 승리를 확정한 적이 있는지) 을 sqlite 에 적는다.
파일은 `server/data/omok.sqlite3` (git 에 올리지 않음, 환경 변수 `OMOK_DB` 로 바꿀 수 있다).
대국은 요청에 실린 수순만으로 진행하므로, 기록이 실패하거나 세션이 없어도 그대로 둘 수 있다.

승패 집계는 뷰 `session_results` 의 `result` 열로 한다 (규칙은 `server/main.py` 의 `init_db`).

| 판 | result |
|---|---|
| 사람이 이기고 끝남 (무르기를 썼어도) | `human` |
| AI 가 이기고 끝남 | `ai` |
| 끝나지 않고 30분 동안 바뀌지 않음 + AI 가 승리를 확정한 적이 있음 (진 판을 두다 나감) | `ai` (`forfeit` = 1) |
| 끝나지 않고 30분 동안 바뀌지 않음 + 확정한 적 없음 | 비어 있음 (집계에서 뺀다) |

```sh
# 승패 집계 (모델 / 난이도별)
sqlite3 -header -column server/data/omok.sqlite3 \
  "SELECT model, level, result, count(*) FROM session_results WHERE result IS NOT NULL GROUP BY model, level, result"

# 최근 5분 안에 판이 바뀐 세션 (= 지금 두고 있는 판)
sqlite3 -header -column server/data/omok.sqlite3 \
  "SELECT substr(id,1,6) id, model, level, human, n_moves, winner, undos, updated_at FROM sessions
   WHERE updated_at > strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now', '-5 minutes') ORDER BY updated_at DESC"
```

## 규칙 wasm 다시 만들기

`web/src/wasm/` 은 `omok-ai/omok_rules/wasm` 의 빌드 결과물이다. 규칙 엔진이 바뀌면 다시 만든다
(wasm-bindgen-cli 0.2.93 필요).

```powershell
cd omok-ai\omok_rules
cargo build -p omok-rules-wasm --target wasm32-unknown-unknown --release
wasm-bindgen --target web --out-dir ..\..\web\src\wasm target\wasm32-unknown-unknown\release\omok_rules_wasm.wasm
```
