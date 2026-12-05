import { useRef, useState } from "react";
import GameScreen from "./components/GameScreen";
import StartScreen from "./components/StartScreen";
import { FADE_MS, saveLevel, type Level } from "./config";
import type { Stone } from "./rules";

type View = { view: "start" } | { view: "game"; human: Stone; level: Level; blind: boolean };
type Layer = View & { id: number; entering: boolean };

export default function App() {
  const [layers, setLayers] = useState<Layer[]>([{ view: "start", id: 0, entering: false }]);
  const nextId = useRef(1);

  /** 화면 전환 (시작 / 나가기 / 새 판). 새 화면이 이전 화면 위에 겹쳐서 FADE_MS 동안 서서히 나타나고,
   *  다 나타나면 이전 화면을 없앤다. 새 판도 화면을 새로 만드는 것이라 같은 방식이다. */
  const show = (next: View) => {
    const id = nextId.current++;
    setLayers((ls) => [...ls, { ...next, id, entering: true }]);
    setTimeout(() => {
      setLayers((ls) => ls.filter((l) => l.id >= id).map((l) => (l.id === id ? { ...l, entering: false } : l)));
    }, FADE_MS);
  };

  /** 새 판: 고른 난이도는 그 모드에서 다음에 고를 때의 기본값으로 기억해 둔다 */
  const start = (human: Stone, level: Level, blind: boolean) => {
    saveLevel(level, blind);
    show({ view: "game", human, level, blind });
  };

  return layers.map((l) => (
    <div key={l.id} className={l.entering ? "animate-fade-in fixed inset-0 z-30 overflow-auto" : ""}>
      {l.view === "start" ? (
        <StartScreen onStart={start} />
      ) : (
        <GameScreen
          human={l.human}
          level={l.level}
          blind={l.blind}
          onHome={() => show({ view: "start" })}
          onRetry={start}
        />
      )}
    </div>
  ));
}
