# omok-web

브라우저에서 AI 와 두는 오목 (렌주룰). [omok-ai](https://github.com/SnippetSH/omok-ai) 엔진 서빙

- 흑 / 백과 난이도 (HARD · NORMAL · EASY · VERY EASY) 를 골라 시작
- AI 가 생각하는 동안 고민 중인 자리와 승률 표시
- 흑 금수 (3-3 · 4-4 · 장목) 판정, 무르기


## 모델

omok-ai 에서 학습해 내보낸 export 폴더
(`model_structure.json` + `model_weights.pt`) 를 `server/models/` 아래에 넣는다. 폴더 이름이 곧 모델 이름이다.

```
server/models/
  20261204_212524_ep20/
    model_structure.json
    model_weights.pt
```

## 난이도

새 판을 시작할 때 (시작 화면의 Go, 대국 화면의 Retry) 돌 색과 함께 고른다. 판 도중에는 바꿀 수 없다.

| 화면 | `level` | AI 가 두는 방식 |
|---|---|---|
| HARD | `high` | 주어진 시간만큼 탐색하고, 연속 사로 이기는 수순 (VCF) 을 끝까지 읽는다 |
| NORMAL | `mid` | 탐색 300회, VCF 는 공격 수 3개까지. 최선과 승률 8%p 안의 수 중 무작위 |
| EASY | `low` | 탐색 50회, VCF 는 공격 수 2개까지. 방문 횟수에 비례해 뽑는다 |
| VERY EASY | `lowest` | 탐색 / VCF 없이 모델이 고른 수를 확률대로 뽑는다 |

어느 단계에서나 5목을 완성할 수 있으면 두고, 상대의 5목 자리는 막는다.
단계의 내용은 엔진 쪽 설정이다: [omok-ai/docs/difficulty_levels.md](https://github.com/SnippetSH/omok-ai/blob/master/docs/difficulty_levels.md).
