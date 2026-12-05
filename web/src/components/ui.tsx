// 여러 화면이 같이 쓰는 작은 부품: 모달, 알약 버튼, 원형 아이콘 버튼
import { useEffect, useRef, useState, type ReactNode } from "react";
import { FADE_MS } from "../config";

/** 화면을 흐리게 덮는 모달. children 은 가운데(또는 align="bottom" 이면 아래)에 놓인다.
 * onClose 를 주면 바깥을 누르거나 Esc 를 눌렀을 때 불린다 (모달만 닫는 용도).
 * 열리고 닫힐 때 FADE_MS 동안 흐려지며 바뀐다. 닫히는 동안에는 화면에 남아 있지만 클릭은 받지 않는다. */
export function Modal({
  open,
  align = "center",
  onClose,
  children,
}: {
  open: boolean;
  align?: "center" | "bottom";
  onClose?: () => void;
  children: ReactNode;
}) {
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") closeRef.current?.();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  // mounted: DOM 에 있는지, shown: 보이는 상태인지. 닫을 때는 shown 을 먼저 끄고 페이드가 끝난 뒤 DOM 에서 뺀다
  const [mounted, setMounted] = useState(open);
  const [shown, setShown] = useState(false);
  useEffect(() => {
    if (open) {
      setMounted(true);
      // 투명한 상태로 한 번 그려진 다음에 켜야 전환 효과가 걸린다
      let id = requestAnimationFrame(() => {
        id = requestAnimationFrame(() => setShown(true));
      });
      return () => cancelAnimationFrame(id);
    }
    setShown(false);
    const t = setTimeout(() => setMounted(false), FADE_MS);
    return () => clearTimeout(t);
  }, [open]);

  if (!mounted) return null;
  const hidden = align === "bottom" ? "translate-y-4 opacity-0" : "scale-95 opacity-0";
  return (
    <div className={`fixed inset-0 z-20 ${shown ? "" : "pointer-events-none"}`}>
      {/* 흐림 효과(backdrop-blur)는 부모의 투명도로는 같이 흐려지지 않아서, 배경과 내용에 각각 전환을 건다 */}
      <div
        className={`absolute inset-0 bg-black/50 backdrop-blur-sm transition-opacity duration-200 ${shown ? "opacity-100" : "opacity-0"}`}
        onClick={onClose}
      />
      <div
        className={`pointer-events-none absolute inset-0 flex justify-center ${align === "bottom" ? "items-end" : "items-center"}`}
      >
        <div className={`transition duration-200 ease-out ${shown ? "pointer-events-auto opacity-100" : hidden}`}>{children}</div>
      </div>
    </div>
  );
}

export function PillButton({ children, onClick }: { children: ReactNode; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      className="h-12 min-w-[148px] rounded-full bg-ink px-8 font-display text-lg tracking-wide text-white shadow-[2px_3px_0_0_#ffffff,3px_4px_0_0_#111111] active:translate-y-px"
    >
      {children}
    </button>
  );
}

export function TextButton({ children, onClick, light }: { children: ReactNode; onClick: () => void; light?: boolean }) {
  return (
    <button onClick={onClick} className={`text-lg underline underline-offset-2 ${light ? "text-white" : "text-[#555555]"}`}>
      {children}
    </button>
  );
}

export function BackButton({ onClick }: { onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      aria-label="나가기"
      className="flex h-10 w-10 items-center justify-center rounded-full bg-ink text-white"
    >
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M20 12H5M11 5l-7 7 7 7" />
      </svg>
    </button>
  );
}

export function RetryButton({ onClick }: { onClick: () => void }) {
  return (
    <button onClick={onClick} aria-label="다시 하기" className="flex h-10 w-10 items-center justify-center rounded-full text-[#555555]">
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
        <path d="M20 12a8 8 0 1 1-2.6-5.9" />
        <path d="M20 4v5h-5" />
      </svg>
    </button>
  );
}

/** 보드 아래의 무르기 버튼 */
export function UndoButton({ onClick, disabled }: { onClick: () => void; disabled: boolean }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className="flex h-11 items-center gap-2 rounded-full border-[1.5px] border-ink bg-white px-6 font-display text-base tracking-wide text-ink active:translate-y-px disabled:cursor-default disabled:opacity-30"
    >
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
        <path d="M9 14 4 9l5-5" />
        <path d="M4 9h10a6 6 0 0 1 0 12h-3" />
      </svg>
      UNDO
    </button>
  );
}

/** 보드 아래의 힌트 버튼 (블라인드 판). left: 남은 횟수 */
export function HintButton({ onClick, disabled, left }: { onClick: () => void; disabled: boolean; left: number }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      aria-label={`힌트 (남은 횟수 ${left})`}
      className="flex h-11 items-center gap-2 rounded-full border-[1.5px] border-ink bg-white px-6 font-display text-base tracking-wide text-ink active:translate-y-px disabled:cursor-default disabled:opacity-30"
    >
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
        <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7-10-7-10-7Z" />
        <circle cx="12" cy="12" r="3" />
      </svg>
      HINT {left}
    </button>
  );
}

/** 바둑돌 모양 버튼: 검은 돌 안에 짧은 글자 (시작화면의 Go, 나가기 확인의 Ok). white 면 흰 돌 */
export function StoneButton({
  children,
  onClick,
  size = 68,
  white,
}: {
  children: ReactNode;
  onClick: () => void;
  size?: number;
  white?: boolean;
}) {
  return (
    <button
      onClick={onClick}
      style={{ width: size, height: size, fontSize: size * 0.42 }}
      className={`flex shrink-0 items-center justify-center rounded-full font-display leading-none active:translate-y-px ${
        white ? "border-2 border-ink bg-white text-ink" : "bg-ink text-white"
      }`}
    >
      {children}
    </button>
  );
}
