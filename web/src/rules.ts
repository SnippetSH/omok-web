// 렌주 규칙 판정: omok-ai/omok_rules 의 wasm 바인딩 (서버의 Python 엔진과 같은 Rust 코어).
// src/wasm 은 빌드 결과물이다. 다시 만드는 방법은 README 참고.
import init, { check_44, check_overline, check_win, init_obj, is_forbidden, type Check } from "./wasm/omok_rules_wasm";

export const N = 15;
export const BLACK = 1;
export const WHITE = -1;
export type Stone = typeof BLACK | typeof WHITE;

let ready: Promise<unknown> | null = null;

/** wasm 을 불러온다 (한 번만). 판정 함수는 이게 끝난 뒤에 쓸 수 있다. */
export function loadRules(): Promise<unknown> {
  return (ready ??= init());
}

/** 수순(인덱스 = y * 15 + x, 흑부터 번갈아) → 보드 (흑 1 / 백 -1 / 빈칸 0) */
export function boardOf(moves: number[]): Int32Array {
  const board = new Int32Array(N * N);
  moves.forEach((p, k) => (board[p] = k % 2 === 0 ? BLACK : WHITE));
  return board;
}

function withCheck<T>(board: Int32Array, p: number, f: (c: Check) => T): T {
  const c = init_obj(board, p % N, Math.floor(p / N));
  try {
    return f(c);
  } finally {
    c.free();
  }
}

/** p 에 방금 둔 돌로 이겼는지 (흑은 정확히 5목, 백은 5목 이상). board 에는 p 의 돌이 이미 있어야 한다. */
export function isWin(board: Int32Array, p: number): boolean {
  return withCheck(board, p, check_win);
}

/** 흑이 빈칸 p 에 두면 금수인지. 금수면 종류, 아니면 null */
export function forbiddenKind(board: Int32Array, p: number): "장목" | "4-4" | "3-3" | null {
  const b = board.slice();
  b[p] = BLACK;
  return withCheck(b, p, (c) => {
    if (!is_forbidden(c)) return null;
    if (check_overline(c)) return "장목";
    return check_44(c) ? "4-4" : "3-3";
  });
}
