/** 시작화면 로고 글자 */
export const LOGO_TEXT = "OMO";

/** AI 가 유리해지면 보드 위에 띄우는 약올리는 이모티콘. 유리할수록 단계가 올라간다 */
export const TAUNT_RATES = [ // AI 승률이 rate 이상일 때. 높은 것부터 적는다 (먼저 맞는 것을 쓴다)
  { rate: 0.92, emoji: "😜" },
  { rate: 0.85, emoji: "😏" },
] as const;
/** AI 가 승리 수순을 찾았을 때 (승률보다 먼저 본다), 그리고 AI 가 이긴 뒤 */
export const TAUNT_PROVEN = "🥱";
/** 지금 띄울 이모티콘 (없으면 null). aiRate: AI 승률 (모르면 null), proven: AI 가 승리 수순을 찾았는지 */
export function tauntEmoji(aiRate: number | null, proven: boolean): string | null {
  if (proven) return TAUNT_PROVEN;
  if (aiRate === null) return null;
  return TAUNT_RATES.find((t) => aiRate >= t.rate)?.emoji ?? null;
}

/** 모달 여닫기 / 화면 전환 페이드 시간 (ms). index.css 의 --animate-fade-in 과 같은 값으로 둔다 */
export const FADE_MS = 200;

/** 대국이 끝난 뒤 결과 모달을 띄우기까지의 시간 (ms). 마지막 수를 볼 틈을 준다 */
export const RESULT_DELAY = 900;

/** 난이도. id 는 서버 / 엔진이 쓰는 이름 (omok-ai/docs/difficulty_levels.md, engine.AI.LEVELS), label 은 화면에 쓰는 이름.
 * 새 판을 시작할 때 (Go / Retry) 만 고를 수 있다 */
export const LEVELS = [
  { id: "high", label: "HARD" },
  { id: "mid", label: "NORMAL" },
  { id: "low", label: "EASY" },
  { id: "lowest", label: "VERY EASY" },
] as const;
/** 블라인드 (돌 색과 수순 번호를 가리고 두는 판) 의 난이도. 둘 다 AI 가 VCF (연속 사로 이기는 수순) 를 보지 않는다:
 * lowest 는 탐색 없이 5목 완성 / 사 막기만, mcts30 은 거기에 탐색 30회 */
export const BLIND_LEVELS = [
  { id: "mcts30", label: "HARD" },
  { id: "lowest", label: "EASY" },
] as const;
export type Level = (typeof LEVELS)[number]["id"] | (typeof BLIND_LEVELS)[number]["id"];
export const levelsOf = (blind: boolean): readonly { id: Level; label: string }[] => (blind ? BLIND_LEVELS : LEVELS);
/** 고른 적이 없을 때의 난이도 */
export const defaultLevel = (blind: boolean): Level => (blind ? "lowest" : "mid");
export const levelLabel = (level: Level, blind: boolean) => levelsOf(blind).find((l) => l.id === level)?.label ?? level;

/** 블라인드 한 판에 쓸 수 있는 힌트 횟수 (server/main.py 의 HINTS 와 같은 값) */
export const HINTS = 3;

// 지난번에 고른 것 (브라우저에 저장해 둔다). 난이도는 일반 / 블라인드를 따로 기억한다
const LEVEL_KEY = "omok.level";
const BLIND_LEVEL_KEY = "omok.blindLevel";
const read = (key: string): string | null => {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
};
const write = (key: string, value: string): void => {
  try {
    localStorage.setItem(key, value);
  } catch {
    // 저장이 막힌 브라우저: 다음에 기본값으로 뜰 뿐이다
  }
};
/** 지난번에 고른 난이도. 없으면 defaultLevel */
export function savedLevel(blind: boolean): Level {
  const v = read(blind ? BLIND_LEVEL_KEY : LEVEL_KEY);
  return levelsOf(blind).find((l) => l.id === v)?.id ?? defaultLevel(blind);
}
export function saveLevel(level: Level, blind: boolean): void {
  write(blind ? BLIND_LEVEL_KEY : LEVEL_KEY, level);
}
