import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { NO_SESSION, createSession, recordHint, requestMove, syncSession } from "../api";
import { HINTS, RESULT_DELAY, TAUNT_PROVEN, levelLabel, tauntEmoji, type Level } from "../config";
import { BLACK, N, WHITE, boardOf, forbiddenKind, isWin, loadRules, type Stone } from "../rules";
import Board from "./Board";
import NewGameModal from "./NewGameModal";
import WinRateBar from "./WinRateBar";
import { BackButton, HintButton, Modal, PillButton, RetryButton, StoneButton, TextButton, UndoButton } from "./ui";

type Props = {
  human: Stone;
  /** 이 판의 난이도. 판 도중에는 바뀌지 않는다 (새 판을 시작할 때만 고른다) */
  level: Level;
  /** 블라인드: 대국 중에는 돌 색 / 수순 번호 / 마지막 수 표시를 가린다. 끝나면 다 보여 준다 */
  blind: boolean;
  onHome: () => void;
  /** 고른 돌 색 / 난이도 / 모드로 새 판 (부모가 이 화면을 새로 만든다) */
  onRetry: (human: Stone, level: Level, blind: boolean) => void;
};

export default function GameScreen({ human, level, blind, onHome, onRetry }: Props) {
  const [moves, setMoves] = useState<number[]>([]);
  const [winner, setWinner] = useState<number | null>(null); // 1 흑 / -1 백 / 0 무승부 / null 진행 중
  const [visits, setVisits] = useState<Record<string, number> | null>(null);
  const [black, setBlack] = useState<number | null>(null); // 흑 승률
  const [aiProven, setAiProven] = useState(false); // AI 승리 수순 확정
  const [thinking, setThinking] = useState(false);
  const [rulesReady, setRulesReady] = useState(false);
  const [notice, setNotice] = useState("");
  const [modal, setModal] = useState<"quit" | "retry" | "result" | null>(null);
  // 블라인드의 힌트: 쓰면 내가 다음 수를 둘 때까지 지금까지 둔 돌의 색이 보인다 (revealed). 한 판에 HINTS 번
  const [hintsUsed, setHintsUsed] = useState(0);
  const [revealed, setRevealed] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  // 이 판의 세션. 화면이 만들어질 때 (Go → 돌 고르기, 새 판) 서버에서 발급받는다
  const session = useRef(NO_SESSION);
  // 내 차례가 된 국면마다의 승률 (수순 길이 → 흑 승률, AI 승리 확정 여부). 무르기로 돌아갈 때 되살린다
  const rated = useRef(new Map<number, { black: number; proven: boolean }>());

  const board = useMemo(() => boardOf(moves), [moves]);
  const toMove: Stone = moves.length % 2 === 0 ? BLACK : WHITE;
  const canPlay = rulesReady && winner === null && !thinking && toMove === human;

  const finish = useCallback((w: number) => {
    setWinner(w);
    setBlack(w === BLACK ? 1 : w === WHITE ? 0 : 0.5);
  }, []);

  /** 수순을 서버에 보내 AI 의 수를 받는다. 탐색 중간 상태(고민하는 칸)와 승률이 스트림으로 온다. */
  const askAi = useCallback(
    (current: number[]) => {
      abortRef.current?.abort();
      const ac = new AbortController();
      abortRef.current = ac;
      setThinking(true);
      requestMove(
        session.current,
        level,
        current,
        (ev) => {
          if (ac.signal.aborted) return;
          if (ev.type === "eval") setBlack(ev.black);
          else if (ev.type === "progress") setVisits(ev.visits);
          else if (ev.type === "done") {
            setMoves([...current, ev.move]);
            setVisits(null);
            setThinking(false);
            setAiProven(ev.proven === 1);
            if (ev.winner === null) {
              setBlack(ev.black);
              rated.current.set(current.length + 1, { black: ev.black, proven: ev.proven === 1 });
            } else finish(ev.winner);
          } else throw new Error(ev.message);
        },
        ac.signal,
      ).catch((e: unknown) => {
        if (ac.signal.aborted) return;
        setVisits(null);
        setThinking(false);
        setNotice(e instanceof TypeError ? "AI 서버에 연결하지 못했습니다" : String((e as Error).message ?? e));
      });
    },
    [finish, level],
  );

  // 시작: 세션을 발급받고 규칙 wasm 을 불러온다. 내가 백이면 AI 가 먼저 둔다
  useEffect(() => {
    session.current = createSession(human, level, blind);
    loadRules().then(() => setRulesReady(true));
    if (human === WHITE) askAi([]);
    return () => abortRef.current?.abort();
  }, [human, level, blind, askAi]);

  useEffect(() => {
    if (!notice) return;
    const t = setTimeout(() => setNotice(""), 2500);
    return () => clearTimeout(t);
  }, [notice]);

  // 대국이 끝나면 잠깐 뒤에 결과 모달
  useEffect(() => {
    if (winner === null) return;
    const t = setTimeout(() => setModal("result"), RESULT_DELAY);
    return () => clearTimeout(t);
  }, [winner]);

  const play = (p: number) => {
    if (!canPlay || board[p] !== 0) return;
    if (human === BLACK) {
      const kind = forbiddenKind(board, p);
      if (kind) {
        setNotice(`금수 자리입니다 (${kind})`);
        return;
      }
    }
    const next = [...moves, p];
    setMoves(next);
    setNotice("");
    setRevealed(false); // 힌트로 보이던 색은 내 수를 두면 다시 가려진다
    const won = isWin(boardOf(next), p);
    if (won || next.length === N * N) {
      finish(won ? human : 0);
      syncSession(session.current, next); // AI 를 부르지 않고 끝난 판: 서버에 마지막 수를 알린다
    } else askAi(next);
  };

  // 무르기: 내 차례였던 국면까지 되돌린다 (AI 의 수 + 내 수). 끝난 판에서도 된다
  const myMoves = Math.floor((moves.length + (human === BLACK ? 1 : 0)) / 2);
  const canUndo = !thinking && myMoves > 0;
  const undo = () => {
    if (!canUndo) return;
    let n = moves.length - 1;
    while ((n % 2 === 0 ? BLACK : WHITE) !== human) n--;
    const back = rated.current.get(n);
    setMoves(moves.slice(0, n));
    syncSession(session.current, moves.slice(0, n));
    setWinner(null);
    setModal(null);
    setNotice("");
    setBlack(back ? back.black : null);
    setAiProven(back ? back.proven : false);
  };

  // 힌트: 내 차례에만 쓸 수 있다 (AI 가 생각하는 동안에는 막는다). 무르기를 해도 쓴 횟수는 돌아오지 않는다
  const hintsLeft = HINTS - hintsUsed;
  const canHint = canPlay && !revealed && hintsLeft > 0 && moves.length > 0;
  const hint = () => {
    if (!canHint) return;
    setHintsUsed(hintsUsed + 1);
    setRevealed(true);
    recordHint(session.current);
  };
  const stones = !blind || winner !== null ? "full" : revealed ? "colors" : "hidden";

  const aiRate = black === null ? null : human === BLACK ? 1 - black : black;
  const aiWon = winner === -human;
  const taunt = winner === null ? tauntEmoji(aiRate, aiProven) : aiWon ? TAUNT_PROVEN : null;

  return (
    <main className="bg-paper flex min-h-dvh justify-center">
      <div className="flex w-full max-w-[460px] flex-col px-4 pt-6 pb-8">
        <div className="relative flex h-16 items-center justify-between">
          <BackButton onClick={() => setModal("quit")} />
          <div className="pointer-events-none absolute inset-x-0 flex justify-center">
            {taunt && ( // key: 단계가 바뀌면 새로 그려서 등장 애니메이션을 다시 돌린다
              <span key={taunt} className="animate-smirk text-[56px] leading-none" role="img" aria-label="AI 가 이길 것 같습니다">
                {taunt}
              </span>
            )}
          </div>
          <RetryButton onClick={() => setModal("retry")} />
        </div>

        <div className="mt-2">
          <WinRateBar black={black} human={human} />
        </div>
        <div className="mt-4">
          <Board moves={moves} visits={visits} human={human} canPlay={canPlay} stones={stones} onPlay={play} />
        </div>
        <p className="mt-3 h-5 text-center text-sm font-semibold text-[#c0392b]" role="status">
          {notice}
        </p>
        <div className="mt-3 flex justify-center gap-3">
          <UndoButton onClick={undo} disabled={!canUndo} />
          {blind && <HintButton onClick={hint} disabled={!canHint} left={hintsLeft} />}
        </div>
        <p className="mt-4 text-center font-display text-sm tracking-wide text-[#999999]">
          {blind && "BLIND · "}
          {levelLabel(level, blind)}
        </p>
      </div>

      <Modal open={modal === "quit"} align="bottom" onClose={() => setModal(null)}>
        <section className="flex w-[300px] flex-col items-center gap-7 rounded-t-lg bg-white px-6 pt-8 pb-6">
          <h2 className="text-2xl">Quit Game?</h2>
          <StoneButton onClick={onHome}>Ok</StoneButton>
          <TextButton onClick={() => setModal(null)}>Back</TextButton>
        </section>
      </Modal>

      {/* 새 판: 모드 / 난이도 / 돌 색을 다시 고른다 (지금 두던 것이 골라져 있다) */}
      <NewGameModal open={modal === "retry"} title="Retry Game?" level={level} blind={blind} onStart={onRetry} onBack={() => setModal(null)} />

      <Modal open={modal === "result"} onClose={() => setModal(null)}>
        <div className="flex flex-col items-center gap-8">
          {aiWon && <span className="text-[72px] leading-none">{TAUNT_PROVEN}</span>}
          <h2 className={`font-display text-4xl ${winner === human ? "text-win" : "text-white"}`}>
            {winner === human ? "YOU WIN !" : winner === 0 ? "DRAW" : "YOU LOSE"}
          </h2>
          <PillButton onClick={() => setModal("retry")}>RETRY</PillButton>
          <TextButton light onClick={onHome}>
            Home
          </TextButton>
        </div>
      </Modal>
    </main>
  );
}
