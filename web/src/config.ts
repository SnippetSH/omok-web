/** 시작화면 로고 글자 */
export const LOGO_TEXT = "OMO";

/** AI 승률이 이 값 이상이면 (또는 AI 승리가 확정되면) 보드 위에 비웃는 이모티콘을 띄운다 */
export const SMIRK_THRESHOLD = 0.9;
export const SMIRK_EMOJI = "😏";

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
export type Level = (typeof LEVELS)[number]["id"];
/** 고른 적이 없을 때의 난이도 */
export const DEFAULT_LEVEL: Level = "mid";
export const levelLabel = (level: Level) => LEVELS.find((l) => l.id === level)!.label;

const LEVEL_KEY = "omok.level";
/** 지난번에 고른 난이도 (브라우저에 저장해 둔다). 없으면 DEFAULT_LEVEL */
export function savedLevel(): Level {
  try {
    const v = localStorage.getItem(LEVEL_KEY);
    return LEVELS.find((l) => l.id === v)?.id ?? DEFAULT_LEVEL;
  } catch {
    return DEFAULT_LEVEL;
  }
}
export function saveLevel(level: Level): void {
  try {
    localStorage.setItem(LEVEL_KEY, level);
  } catch {
    // 저장이 막힌 브라우저: 다음에 기본값으로 뜰 뿐이다
  }
}
