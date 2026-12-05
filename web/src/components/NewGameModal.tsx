import { useEffect, useState } from "react";
import { LEVELS, type Level } from "../config";
import { BLACK, WHITE, type Stone } from "../rules";
import { Modal, TextButton } from "./ui";

/** 새 판을 시작하기 전에 난이도와 돌 색을 고른다 (시작화면의 Go, 대국 화면의 Retry).
 * 난이도는 여기서만 정할 수 있다 — 판 도중에는 못 바꾼다. 돌을 누르면 그 난이도로 바로 시작한다. */
export default function NewGameModal({
  open,
  title,
  level: initial,
  onStart,
  onBack,
}: {
  open: boolean;
  title: string;
  /** 처음에 골라져 있을 난이도 (지난번에 고른 것 / 지금 두던 판의 것) */
  level: Level;
  onStart: (human: Stone, level: Level) => void;
  onBack: () => void;
}) {
  const [level, setLevel] = useState(initial);
  // 열 때마다 처음 값으로 되돌린다 (고르다 닫은 것이 남지 않게)
  useEffect(() => {
    if (open) setLevel(initial);
  }, [open, initial]);

  const stone = (s: Stone, name: string, note: string) => (
    <button
      onClick={() => onStart(s, level)}
      className="flex w-[120px] flex-col items-center gap-2 rounded-xl border-2 border-transparent py-4 hover:border-ink active:border-ink"
    >
      <span className={`h-14 w-14 rounded-full border-2 border-black ${s === BLACK ? "bg-black" : "bg-white"}`} />
      <span className="font-display text-lg leading-none">{name}</span>
      <span className="text-sm font-semibold text-[#777777]">{note}</span>
    </button>
  );
  return (
    <Modal open={open} onClose={onBack}>
      <div className="flex flex-col items-center gap-6">
        <section className="rounded-lg bg-white px-5 pt-7 pb-4 text-center">
          <h2 className="text-2xl">{title}</h2>
          <h3 className="mt-5 text-sm font-semibold tracking-wide text-[#777777]">LEVEL</h3>
          <div className="mt-2 grid grid-cols-2 gap-2" role="radiogroup" aria-label="Level">
            {LEVELS.map((l) => (
              <button
                key={l.id}
                role="radio"
                aria-checked={l.id === level}
                onClick={() => setLevel(l.id)}
                className={`h-10 rounded-full border-[1.5px] border-ink font-display text-sm tracking-wide ${
                  l.id === level ? "bg-ink text-white" : "bg-white text-ink"
                }`}
              >
                {l.label}
              </button>
            ))}
          </div>
          <h3 className="mt-5 text-sm font-semibold tracking-wide text-[#777777]">STONE</h3>
          <div className="flex gap-2">
            {stone(BLACK, "BLACK", "선공")}
            {stone(WHITE, "WHITE", "후공")}
          </div>
        </section>
        <TextButton light onClick={onBack}>
          Back
        </TextButton>
      </div>
    </Modal>
  );
}
