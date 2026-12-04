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

/** 지금까지의 수순을 보내고 AI 의 다음 수를 받는다. 중간 상태는 onEvent 로 온다. */
export async function requestMove(moves: number[], onEvent: (e: AiEvent) => void, signal: AbortSignal): Promise<void> {
  const res = await fetch("/api/move", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ moves }),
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
