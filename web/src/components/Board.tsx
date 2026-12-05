import { useEffect, useMemo, useRef, useState } from "react";
import { BLACK, N, boardOf, forbiddenKind, type Stone } from "../rules";

const PAD_RATIO = 16 / 347; // 판 가장자리 여백 (347px 판에서 16px)
/** 돌 번호에 쓰는 글꼴: index.css 의 --font-display 를 그대로 따른다 */
const displayFont = () =>
  getComputedStyle(document.documentElement).getPropertyValue("--font-display").trim() || "sans-serif";

const STAR_POINTS = [
  [3, 3],
  [11, 3],
  [3, 11],
  [11, 11],
];

type Props = {
  moves: number[];
  /** AI 가 탐색 중일 때: 수 → 방문 횟수 (지금 고민하는 칸) */
  visits: Record<string, number> | null;
  human: Stone;
  /** 지금 사용자가 둘 수 있는지 (내 차례이고 대국 중) */
  canPlay: boolean;
  /** 돌을 어떻게 그릴지. full: 색 + 수순 번호 + 마지막 수 표시 (기본).
   * 블라인드 판에서는 hidden: 모든 돌을 같은 회색으로 (색 / 번호 / 마지막 수 표시 없음), colors: 힌트를 쓴 동안 색만 */
  stones?: "full" | "colors" | "hidden";
  onPlay: (p: number) => void;
};

export default function Board({ moves, visits, human, canPlay, stones = "full", onPlay }: Props) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [size, setSize] = useState(0);
  const [hover, setHover] = useState<number | null>(null);
  const [fontReady, setFontReady] = useState(false);
  const board = useMemo(() => boardOf(moves), [moves]);

  useEffect(() => {
    const ro = new ResizeObserver(([entry]) => setSize(Math.floor(entry.contentRect.width)));
    ro.observe(wrapRef.current!);
    return () => ro.disconnect();
  }, []);

  // 돌 번호 글꼴이 늦게 오면 다시 그린다
  useEffect(() => {
    document.fonts.load(`16px ${displayFont()}`).then(() => setFontReady(true));
  }, []);

  const pad = size * PAD_RATIO;
  const cell = (size - pad * 2) / (N - 1);

  const cellAt = (e: React.PointerEvent | React.MouseEvent): number | null => {
    const rect = canvasRef.current!.getBoundingClientRect();
    const x = Math.round((e.clientX - rect.left - pad) / cell);
    const y = Math.round((e.clientY - rect.top - pad) / cell);
    return x >= 0 && x < N && y >= 0 && y < N ? y * N + x : null;
  };

  const showHover = hover !== null && canPlay && board[hover] === 0 ? hover : null;
  const hoverForbidden = showHover !== null && human === BLACK && forbiddenKind(board, showHover) !== null;

  useEffect(() => {
    const cv = canvasRef.current;
    if (!cv || size <= 0) return;
    const dpr = window.devicePixelRatio || 1;
    cv.width = Math.round(size * dpr);
    cv.height = Math.round(size * dpr);
    const ctx = cv.getContext("2d")!;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const at = (p: number) => [pad + (p % N) * cell, pad + Math.floor(p / N) * cell] as const;
    const end = pad + cell * (N - 1);

    // 판
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, size, size);
    ctx.strokeStyle = "#919191";
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let k = 0; k < N; k++) {
      const v = Math.round(pad + k * cell) + 0.5;
      ctx.moveTo(v, pad);
      ctx.lineTo(v, end);
      ctx.moveTo(pad, v);
      ctx.lineTo(end, v);
    }
    ctx.stroke();
    ctx.fillStyle = "#919191";
    for (const [x, y] of STAR_POINTS) {
      ctx.beginPath();
      ctx.arc(pad + x * cell, pad + y * cell, 3, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.beginPath();
    ctx.arc(pad + 7 * cell, pad + 7 * cell, 4, 0, Math.PI * 2);
    ctx.fill();

    // AI 가 지금 고민하는 칸: 초록 점 (크기 = 방문 비율) + 비율이 큰 칸에는 %
    if (visits) {
      const entries = Object.entries(visits)
        .map(([p, n]) => [Number(p), n] as const)
        .filter(([p]) => board[p] === 0);
      const total = entries.reduce((s, [, n]) => s + n, 0);
      const peak = Math.max(1, ...entries.map(([, n]) => n));
      for (const [p, n] of entries) {
        const [x, y] = at(p);
        ctx.fillStyle = `rgba(0, 190, 80, ${0.25 + 0.6 * (n / peak)})`;
        ctx.beginPath();
        ctx.arc(x, y, cell * (0.1 + 0.3 * Math.sqrt(n / peak)), 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.font = `700 ${Math.max(9, cell * 0.4)}px system-ui, sans-serif`;
      ctx.textAlign = "center";
      ctx.textBaseline = "bottom";
      ctx.lineJoin = "round";
      for (const [p, n] of entries) {
        if (n < total * 0.1) continue;
        const [x, y] = at(p);
        const ty = Math.max(y - cell * 0.42, cell * 0.45);
        const label = `${Math.round((n / total) * 100)}%`;
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 3;
        ctx.strokeText(label, x, ty);
        ctx.fillStyle = "#06752f";
        ctx.fillText(label, x, ty);
      }
    }

    // 돌 + 수순 번호
    const r = cell / 2 - 1;
    const numberFont = displayFont();
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    moves.forEach((p, k) => {
      const [x, y] = at(p);
      const black = k % 2 === 0;
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fillStyle = stones === "hidden" ? "#9b9b9b" : black ? "#000000" : "#ffffff";
      ctx.fill();
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = stones === "hidden" ? "#5c5c5c" : "#000000";
      ctx.stroke();
      if (stones !== "full") return;
      ctx.fillStyle = black ? "#ffffff" : "#000000";
      ctx.font = `${cell / (k >= 99 ? 2.9 : 2.2)}px ${numberFont}`;
      ctx.fillText(String(k + 1), x, y + 1);
    });

    // 마지막 수: 초록 테두리
    if (moves.length && stones === "full") {
      const [x, y] = at(moves[moves.length - 1]);
      ctx.beginPath();
      ctx.arc(x, y, r + 1.5, 0, Math.PI * 2);
      ctx.lineWidth = 2;
      ctx.strokeStyle = "#00c853";
      ctx.stroke();
    }

    // 마우스 위치: 둘 돌 미리보기, 흑 금수 자리면 빨간 ×
    if (showHover !== null) {
      const [x, y] = at(showHover);
      if (hoverForbidden) {
        const d = r * 0.5;
        ctx.strokeStyle = "#d62828";
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(x - d, y - d);
        ctx.lineTo(x + d, y + d);
        ctx.moveTo(x - d, y + d);
        ctx.lineTo(x + d, y - d);
        ctx.stroke();
      } else {
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fillStyle = human === BLACK ? "rgba(0, 0, 0, 0.3)" : "rgba(255, 255, 255, 0.9)";
        ctx.fill();
        if (human !== BLACK) {
          ctx.lineWidth = 1.5;
          ctx.strokeStyle = "rgba(0, 0, 0, 0.35)";
          ctx.stroke();
        }
      }
    }
  }, [size, pad, cell, board, moves, visits, showHover, hoverForbidden, human, fontReady, stones]);

  return (
    <div ref={wrapRef} className="w-full overflow-hidden rounded border-2 border-line bg-white">
      <canvas
        ref={canvasRef}
        className="block touch-manipulation"
        style={{ width: size, height: size, cursor: canPlay ? "pointer" : "default" }}
        onPointerMove={(e) => e.pointerType === "mouse" && setHover(cellAt(e))}
        onPointerLeave={() => setHover(null)}
        onClick={(e) => {
          const p = cellAt(e);
          if (p !== null) onPlay(p);
        }}
      />
    </div>
  );
}
