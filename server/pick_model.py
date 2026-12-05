"""서버가 쓸 모델 고르기. 모델 = export 폴더 (model_structure.json + model_weights.pt), 이름 = 폴더 이름.

찾는 곳 (models/ 는 omok-ai 에서 git 에 올리지 않으므로 서브모듈에는 없다)
    server/models → omok-ai/train/models → 옆 폴더의 Omok/train/models
    환경 변수 OMOK_MODEL_DIR 에 폴더를 주면 위 대신 그 폴더만 본다.

여러 개를 고를 수 있다. 서버는 고른 모델을 전부 올려 두고, 세션 (한 판) 마다 그중 하나를 무작위로 뽑아 상대시킨다.

고르는 순서
    1. 환경 변수 OMOK_MODEL    이름, 이름의 일부, 또는 export 폴더 경로. 여러 개면 쉼표로 나눈다
    2. 저장해 둔 선택           아래 명령으로 저장한다 (server/data/model.txt, 한 줄에 하나)
    3. 이름순으로 가장 뒤의 것  (이름이 날짜로 시작하므로 가장 최근 것)
이름의 일부는 하나로 좁혀져야 한다: 이름이 같은 것 → 그 글자로 끝나는 것 → 그 글자가 든 것 순으로 찾는다
(ep20 은 ..._ep20 하나만 가리킨다. ..._ep20_8 은 ep20_8 로).

사용 (server 폴더에서. web 폴더에서는 npm run model -- <이름>)
    uv run python pick_model.py              목록 (* = 지금 서버를 띄우면 쓸 모델)
    uv run python pick_model.py ep08         ep08 로 끝나는 모델 하나로 저장
    uv run python pick_model.py ep20 ep20_8  두 모델로 저장 (세션마다 둘 중 하나를 무작위로)
    uv run python pick_model.py latest       저장한 선택을 지운다 (다시 가장 최근 것)
바꾼 뒤에는 서버를 다시 띄워야 반영된다.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASES = [ROOT / "models", ROOT.parent / "omok-ai" / "train" / "models", ROOT.parent.parent / "Omok" / "train" / "models"]
SAVED = ROOT / "data" / "model.txt"


def bases() -> list[Path]:
    env = os.environ.get("OMOK_MODEL_DIR")
    return [Path(env)] if env else BASES


def is_export(p: Path) -> bool:
    return (p / "model_structure.json").is_file()


def available() -> list[Path]:
    """찾은 export 폴더 전부, 이름순. 같은 이름이 여러 곳에 있으면 앞선 곳의 것"""
    found: dict[str, Path] = {}
    for base in bases():
        if is_export(base):  # OMOK_MODEL_DIR 에 export 폴더를 바로 준 경우
            found.setdefault(base.name, base)
        for s in base.glob("*/model_structure.json"):
            found.setdefault(s.parent.name, s.parent)
    return [found[name] for name in sorted(found)]


def find(name: str, models: list[Path]) -> Path:
    """이름 / 이름의 일부 / 경로 → export 폴더. 없거나 여럿이면 ValueError"""
    if is_export(Path(name).expanduser()):
        return Path(name).expanduser().resolve()
    hits = ([m for m in models if m.name == name] or [m for m in models if m.name.endswith(name)]
            or [m for m in models if name in m.name])
    if len(hits) == 1:
        return hits[0]
    names = ", ".join(m.name for m in (hits or models)) or "(없음)"
    raise ValueError(f"'{name}' 에 맞는 모델이 {'여럿입니다' if hits else '없습니다'}: {names}")


def saved() -> list[str]:
    if not SAVED.is_file():
        return []
    return [line.strip() for line in SAVED.read_text(encoding="utf-8").splitlines() if line.strip()]


def find_all(names: list[str], models: list[Path]) -> list[Path]:
    """이름 여러 개 → export 폴더들 (겹치는 것은 한 번만, 적힌 순서대로). 하나라도 못 찾으면 ValueError"""
    found: list[Path] = []
    for name in names:
        model = find(name, models)
        if model not in found:
            found.append(model)
    return found


def choose() -> tuple[list[Path], str]:
    """서버가 쓸 모델들 (세션마다 이 중 하나를 뽑는다) 과 그렇게 고른 이유. 못 고르면 종료"""
    models = available()
    env = [name.strip() for name in os.environ.get("OMOK_MODEL", "").split(",") if name.strip()]
    if env:
        try:
            return find_all(env, models), "OMOK_MODEL"
        except ValueError as e:
            sys.exit(f"OMOK_MODEL: {e}")
    if not models:
        sys.exit("모델을 찾지 못했습니다. export 폴더를 server/models/ 에 넣거나 OMOK_MODEL 로 경로를 지정하세요: "
                 + ", ".join(map(str, bases())))
    names = saved()
    if names:
        try:
            return find_all(names, models), "저장한 선택"
        except ValueError:  # 저장해 둔 모델을 지웠거나 옮긴 경우: 서버는 띄운다
            print(f"저장한 선택 ({', '.join(names)}) 을 찾지 못해 가장 최근 모델을 씁니다 ({SAVED})")
    return [models[-1]], "가장 최근"


def describe(model: Path) -> str:
    """목록 한 줄: 구조 / epoch / 검증 정확도 (정책 1순위, 가치)"""
    try:
        s = json.loads((model / "model_structure.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "(model_structure.json 을 읽지 못함)"
    c, m = s.get("config", {}), s.get("metadata", {})
    v = m.get("val_metrics", {})
    size = f" {c['blocks']}x{c['channels']}" if "blocks" in c else ""
    parts = [f"{c.get('arch', '?')}{size}"]
    if "epoch" in m:
        parts.append(f"epoch {m['epoch']}")
    if "acc" in v:
        parts.append(f"정책 {v['acc'] * 100:.1f}%")
    if "vacc" in v:
        parts.append(f"가치 {v['vacc'] * 100:.1f}%")
    return ", ".join(parts)


def show() -> None:
    models = available()
    if not models:
        print("모델이 없습니다: " + ", ".join(map(str, bases())))
        return
    chosen, why = choose()
    width = max(len(m.name) for m in models)
    for m in models:
        print(f"{'*' if m in chosen else ' '} {m.name:<{width}}  {describe(m)}")
    for m in chosen:
        if m not in models:  # 경로로 고른, 목록 밖의 모델
            print(f"* {m}  {describe(m)}")
    many = " — 세션마다 이 중 하나를 무작위로" if len(chosen) > 1 else ""
    print(f"\n* 서버를 띄우면 쓸 모델 ({why}){many}. 바꾸기: pick_model.py <이름 또는 그 일부> [...], "
          "가장 최근 것으로: pick_model.py latest")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    if args and args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    if args == ["latest"]:
        SAVED.unlink(missing_ok=True)
    elif args:
        models = available()
        try:
            chosen = find_all(args, models)
        except ValueError as e:
            sys.exit(str(e))
        SAVED.parent.mkdir(parents=True, exist_ok=True)
        # server/models 밖에서 경로로 고른 모델은 경로째로 적는다 (이름만으로는 다시 못 찾는다)
        SAVED.write_text("".join((m.name if m in models else str(m)) + "\n" for m in chosen), encoding="utf-8")
        if os.environ.get("OMOK_MODEL"):
            print("주의: 환경 변수 OMOK_MODEL 이 있으면 저장한 선택보다 그쪽이 먼저입니다")
    show()
    if args:
        print("서버가 떠 있으면 다시 띄워야 반영됩니다")


if __name__ == "__main__":
    main()
