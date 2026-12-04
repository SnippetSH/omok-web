import { BLACK, WHITE, type Stone } from "../rules";

/** 흑·백 승률 막대. black = 흑 승률 (0 ~ 1), 아직 평가가 없으면 null */
export default function WinRateBar({ black, human }: { black: number | null; human: Stone }) {
  const pct = black === null ? null : Math.round(black * 100);
  const tag = (side: Stone) => (
    <span className="rounded-full bg-ink px-2 py-px font-display text-[13px] leading-5 text-white">
      {side === human ? "YOU" : "AI"}
    </span>
  );
  return (
    <div className="w-full" aria-label="승률">
      <div className="flex items-center justify-between text-sm font-extrabold">
        <span className="flex items-center gap-1.5">
          <span className="h-3.5 w-3.5 rounded-full bg-black" />
          {tag(BLACK)}
          <span className="tabular-nums">{pct === null ? "–" : `${pct}%`}</span>
        </span>
        <span className="flex items-center gap-1.5">
          <span className="tabular-nums">{pct === null ? "–" : `${100 - pct}%`}</span>
          {tag(WHITE)}
          <span className="h-3.5 w-3.5 rounded-full border-[1.5px] border-black bg-white" />
        </span>
      </div>
      <div className="mt-1.5 h-3.5 overflow-hidden rounded-full border-[1.5px] border-black bg-white">
        <div className="h-full bg-black transition-[width] duration-500 ease-out" style={{ width: `${pct ?? 50}%` }} />
      </div>
    </div>
  );
}
