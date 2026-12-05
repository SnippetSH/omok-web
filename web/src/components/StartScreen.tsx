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

export default function StartScreen({ onStart }: { onStart: (human: Stone, level: Level, blind: boolean) => void }) {
  // 어느 Go 를 눌렀는지 (null = 모달 닫힘). shown 은 닫히는 동안에도 모달 내용이 바뀌지 않게 마지막 값을 들고 있는다
  const [choosing, setChoosing] = useState<boolean | null>(null);
  const [shown, setShown] = useState(false);
  const open = (blind: boolean) => {
    setShown(blind);
    setChoosing(blind);
  };
  // Go 가 둘: 검은 돌은 일반, 흰 돌은 블라인드 (돌 색과 수순을 가리고 두는 판). 이름은 돌 아래에 적는다
  const go = (blind: boolean) => (
    <div className="relative">
      <StoneButton white={blind} onClick={() => open(blind)}>
        Go
      </StoneButton>
      <span className="absolute top-full left-1/2 mt-3 -translate-x-1/2 font-display text-sm tracking-wide whitespace-nowrap text-[#777777]">
        {blind ? "BLIND" : "NORMAL"}
      </span>
    </div>
  );
  return (
    <main className="bg-paper flex min-h-dvh flex-col items-center">
      <div className="mt-[26dvh]">
        <Logo />
      </div>
      <div className="mt-[14dvh] flex w-full items-center">
        <div className="h-[1.5px] flex-1 bg-ink" />
        <div className="flex items-center gap-12 px-6">
          {go(false)}
          {go(true)}
        </div>
        <div className="h-[1.5px] flex-1 bg-ink" />
      </div>
      {/* Go 를 누르면 그 모드의 난이도와 돌 색을 고른다 */}
      <NewGameModal
        open={choosing !== null}
        title="New Game"
        level={savedLevel(shown)}
        blind={shown}
        onStart={onStart}
        onBack={() => setChoosing(null)}
      />
    </main>
  );
}
