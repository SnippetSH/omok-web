// 로컬 AI 서버 (server/main.py) 호출. 응답은 한 줄에 JSON 하나씩 오는 스트림이다.

export type AiEvent =
  | { type: "eval"; black: number } // 생각 시작 전, 모델이 본 흑 승률
  | { type: "progress"; visits: Record<string, number> } // 지금 고민하는 칸 → 방문 횟수
  | {
      type: "done";
      move: number;
      black: number; // 흑 승률
      ai: number; // AI 승률
      proven: number; // 1 = AI 승리 확정, -1 = AI 패배 확정, 0 = 미확정
      reason: string;
      winner: number | null; // AI 의 수까지 둔 뒤: 1 흑 / -1 백 / 0 무승부 / null 진행 중
    }
  | { type: "error"; message: string };

/** 한 판의 세션 id. 발급에 실패하면 null — 서버에 기록만 안 남고 대국은 그대로 된다. */
export type Session = Promise<string | null>;
export const NO_SESSION: Session = Promise.resolve(null);

const JSON_HEADERS = { "Content-Type": "application/json" };

const PLAYER_KEY = "omok.player";
/** 이 브라우저의 플레이어 id. 처음 한 번 무작위로 만들어 브라우저에 저장해 두고 계속 쓴다 (서버가 판을 플레이어별로 모을 때 쓴다).
 * 로그인이 아니라 브라우저 단위 구분이다. 저장이 막힌 브라우저면 null — 그 판은 플레이어 없이 기록된다. */
function playerId(): string | null {
  try {
    let id = localStorage.getItem(PLAYER_KEY);
    if (!id) {
      id = crypto.randomUUID();
      localStorage.setItem(PLAYER_KEY, id);
    }
    return id;
  } catch {
    return null;
  }
}

/** 새 판의 세션을 발급받는다. 서버가 세션별로 판 상태를 기록한다 (server/main.py). 실패해도 reject 하지 않는다.
 * 난이도와 블라인드 여부는 여기서 정해져 세션에 적힌다. 상대할 모델도 서버가 이때 고른다 (어느 모델인지는 알려 주지 않는다). */
export function createSession(human: number, level: string, blind: boolean): Session {
  return fetch("/api/session", {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify({ human, level, blind, player: playerId() }),
    signal: AbortSignal.timeout(3000), // 서버가 답이 없어도 첫 수가 오래 막히지 않게
  })
    .then((res) => (res.ok ? res.json() : null))
    .then((j: { session?: string } | null) => j?.session ?? null)
    .catch(() => null);
}

/** 보내는 중인 판 알림. 서버가 판을 한 걸음씩만 받으므로 requestMove 는 이것이 끝난 뒤에 보낸다. */
let syncing: Promise<unknown> = Promise.resolve();

/** AI 를 부르지 않고 바뀐 판만 서버에 알린다 (내 수로 끝난 판, 무르기). 결과는 기다리지 않는다. */
export function syncSession(session: Session, moves: number[]): void {
  syncing = syncing
    .then(() => session)
    .then((id) => {
      if (!id) return;
      return fetch(`/api/session/${id}`, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify({ moves }), keepalive: true });
    })
    .catch(() => {});
}

/** 블라인드 판에서 힌트를 한 번 썼다고 서버에 알린다. 기록용이라 결과를 기다리지 않는다 (횟수 제한은 화면이 센다). */
export function recordHint(session: Session): void {
  void session
    .then((id) => {
      if (!id) return;
      return fetch(`/api/session/${id}/hint`, { method: "POST", keepalive: true });
    })
    .catch(() => {});
}

/** 지금까지의 수순을 보내고 AI 의 다음 수를 받는다. 중간 상태는 onEvent 로 온다.
 * 난이도는 세션에 적힌 것이 쓰인다. 세션을 못 받았으면 서버는 탐색 없는 가장 쉬운 단계로 둔다 (level 은 서버가 더 보지 않는다).
 * 서버가 바쁘면 503 — 그 detail 이 그대로 오류 메시지가 된다. */
export async function requestMove(
  session: Session,
  level: string,
  moves: number[],
  onEvent: (e: AiEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  const id = await session;
  await syncing;
  const res = await fetch("/api/move", {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify(id ? { moves, session: id } : { moves, level }),
    signal,
  });
  if (!res.ok || !res.body) {
    const detail = await res.json().then((j) => j.detail as string, () => "");
    throw new Error(detail || `AI 서버 오류 (${res.status})`);
  }
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += value;
    let cut: number;
    while ((cut = buf.indexOf("\n")) >= 0) {
      const line = buf.slice(0, cut).trim();
      buf = buf.slice(cut + 1);
      if (line) onEvent(JSON.parse(line) as AiEvent);
    }
  }
}
