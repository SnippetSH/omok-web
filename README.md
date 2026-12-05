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

모델 가중치는 omok-ai 에서 git 에 올리지 않으므로 서브모듈에는 없다. 서버는 아래 순서로 export 폴더
(`model_structure.json` + `model_weights.pt`)를 찾아 가장 최근 것을 쓴다.

1. 환경 변수 `OMOK_MODEL_DIR`
2. `server/models/` (git 에 올리지 않음)
3. `omok-ai/train/models/`
4. 옆 폴더의 `Omok/train/models/`

그 밖의 설정: `OMOK_THINK_TIME` (한 수 탐색 시간, 기본 1.0초), `OMOK_TEMPERATURE` (랜덤성, 기본 0.7).
화면 쪽 설정(로고 글자, 비웃는 이모티콘이 뜨는 승률)은 `web/src/config.ts`.

## 세션 기록

화면이 판을 새로 그릴 때마다 (Go → 돌 고르기, 새 판) 서버에서 세션을 하나 발급받는다 = 세션 하나가 한 판.
서버는 세션별 현재 판 (수순 / 승패 / 무르기 횟수 / 사람의 돌 색 / 모델) 을 sqlite 에 적는다.
파일은 `server/data/omok.sqlite3` (git 에 올리지 않음, 환경 변수 `OMOK_DB` 로 바꿀 수 있다).
대국은 요청에 실린 수순만으로 진행하므로, 기록이 실패하거나 세션이 없어도 그대로 둘 수 있다.

```sh
# 최근 5분 안에 판이 바뀐 세션 (= 지금 두고 있는 판)
sqlite3 -header -column server/data/omok.sqlite3 \
  "SELECT substr(id,1,6) id, human, n_moves, winner, undos, updated_at FROM sessions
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
