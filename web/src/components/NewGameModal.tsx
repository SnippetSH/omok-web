import { useEffect, useState } from "react";
import { HINTS, levelLabel, levelsOf, type Level } from "../config";
import { BLACK, WHITE, type Stone } from "../rules";
import { Modal, TextButton } from "./ui";

/** 새 판을 시작하기 전에 난이도와 돌 색을 고른다 (시작화면의 Go, 대국 화면의 Retry).
 * 난이도는 여기서만 정할 수 있다 — 판 도중에는 못 바꾼다. 돌을 누르면 그 난이도로 바로 시작한다.
 * 모드 (일반 / 블라인드) 는 시작화면에서 어느 Go 를 눌렀는지로 정해진다. Retry 는 두던 모드 그대로다.
 * 블라인드는 난이도가 따로 있다 (config.BLIND_LEVELS). */
export default function NewGameModal({
  open,
  title,
  level: initial,
  blind,
  onStart,
  onBack,
}: {
  open: boolean;
  title: string;
  /** 처음에 골라져 있을 난이도 (지난번에 고른 것 / 지금 두던 판의 것) */
  level: Level;
  /** 이 판의 모드. 여기서는 못 바꾼다 */
  blind: boolean;
  onStart: (human: Stone, level: Level, blind: boolean) => void;
  onBack: () => void;
}) {
  const [level, setLevel] = useState(initial);
  // 열 때마다 처음 값으로 되돌린다 (고르다 닫은 것이 남지 않게)
  useEffect(() => {
    if (open) setLevel(initial);
  }, [open, initial]);
  const pill = (on: boolean) =>
    `h-10 rounded-full border-[1.5px] border-ink font-display text-sm tracking-wide ${on ? "bg-ink text-white" : "bg-white text-ink"}`;

  const stone = (s: Stone, name: string, note: string) => (
    <button
      onClick={() => onStart(s, level, blind)}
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
          <p className="mt-2 text-xs font-semibold text-[#777777]">
            {blind ? `BLIND · 돌 색과 수순을 가립니다 · 힌트 ${HINTS}번` : "NORMAL"}
          </p>
          <h3 className="mt-4 text-sm font-semibold tracking-wide text-[#777777]">
            LEVEL <span className="text-[11px] text-ink">({levelLabel(level, blind)})</span>
          </h3>
          {/* 일반은 4개 (2 x 2), 블라인드는 2개를 한 줄에 하나씩 놓아 두 모드의 창 높이를 같게 한다 */}
          <div className={`mt-2 grid gap-2 ${blind ? "grid-cols-1" : "grid-cols-2"}`} role="radiogroup" aria-label="Level">
            {levelsOf(blind).map((l) => (
              <button key={l.id} role="radio" aria-checked={l.id === level} onClick={() => setLevel(l.id)} className={pill(l.id === level)}>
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
