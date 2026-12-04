import { useState } from "react";
import { LOGO_TEXT } from "../config";
import { BLACK, WHITE, type Stone } from "../rules";
import { Modal, StoneButton, TextButton } from "./ui";

// 로고: 양쪽 O 는 속이 흰 테두리 글자, M 만 채운다
function Logo() {
  return (
    <div className="font-display text-[76px] leading-[0.62] tracking-[0.04em] text-ink select-none" aria-label={LOGO_TEXT}>
      {[...LOGO_TEXT].map((ch, k) => (
        <span key={k} className={ch === "O" ? "outline-letter" : ""} aria-hidden>
          {ch}
        </span>
      ))}
    </div>
  );
}

export default function StartScreen({ onPick }: { onPick: (s: Stone) => void }) {
  const [choosing, setChoosing] = useState(false);
  return (
    <main className="bg-paper flex min-h-dvh flex-col items-center">
      <div className="mt-[26dvh]">
        <Logo />
      </div>
      <div className="mt-[14dvh] flex w-full items-center gap-6">
        <div className="h-[1.5px] flex-1 bg-ink" />
        <StoneButton onClick={() => setChoosing(true)}>Go</StoneButton>
        <div className="h-[1.5px] flex-1 bg-ink" />
      </div>
      <ChooseStoneModal open={choosing} onPick={onPick} onBack={() => setChoosing(false)} />
    </main>
  );
}

/** Go 를 누르면 뜨는 돌 색 선택 */
function ChooseStoneModal({ open, onPick, onBack }: { open: boolean; onPick: (s: Stone) => void; onBack: () => void }) {
  const option = (stone: Stone, name: string, note: string) => (
    <button
      onClick={() => onPick(stone)}
      className="flex w-[120px] flex-col items-center gap-2 rounded-xl border-2 border-transparent py-4 hover:border-ink active:border-ink"
    >
      <span className={`h-14 w-14 rounded-full border-2 border-black ${stone === BLACK ? "bg-black" : "bg-white"}`} />
      <span className="font-display text-lg leading-none">{name}</span>
      <span className="text-sm font-semibold text-[#777777]">{note}</span>
    </button>
  );
  return (
    <Modal open={open} onClose={onBack}>
      <div className="flex flex-col items-center gap-6">
        <section className="rounded-lg bg-white px-5 pt-7 pb-4 text-center">
          <h2 className="text-2xl">Choose Stone</h2>
          <div className="mt-4 flex gap-2">
            {option(BLACK, "BLACK", "선공")}
            {option(WHITE, "WHITE", "후공")}
          </div>
        </section>
        <TextButton light onClick={onBack}>
          Back
        </TextButton>
      </div>
    </Modal>
  );
}
