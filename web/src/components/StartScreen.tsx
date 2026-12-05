import { useState } from "react";
import { LOGO_TEXT, savedLevel, type Level } from "../config";
import type { Stone } from "../rules";
import NewGameModal from "./NewGameModal";
import { StoneButton } from "./ui";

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

export default function StartScreen({ onStart }: { onStart: (human: Stone, level: Level) => void }) {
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
      {/* Go 를 누르면 난이도와 돌 색을 고른다 */}
      <NewGameModal open={choosing} title="New Game" level={savedLevel()} onStart={onStart} onBack={() => setChoosing(false)} />
    </main>
  );
}
