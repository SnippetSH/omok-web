"""관리자 페이지 (/query) 의 HTML. 난이도별 결과 집계와 세션 목록."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape

from ai_runner import BLIND_LEVELS, NORMAL_LEVELS
from sessions import SessionRow

STONE = {1: "흑", -1: "백"}
RESULT_LABEL = {"human": "사람 승", "ai": "AI 승", "draw": "무승부"}
# 한국은 서머타임이 없어 고정 +9 로 충분하다 (zoneinfo 는 Windows 에서 tzdata 패키지가 따로 필요하다)
KST = timezone(timedelta(hours=9), "KST")

STYLE = """
body { font: 14px/1.5 system-ui, sans-serif; margin: 24px; color: #222; }
h1 { font-size: 20px; } h2 { font-size: 16px; margin-top: 32px; }
table { border-collapse: collapse; }
th, td { border: 1px solid #ddd; padding: 4px 10px; text-align: right; white-space: nowrap; }
th { background: #f4f4f4; } td.l { text-align: left; }
tr.live td { background: #f0f8ff; }
.muted { color: #888; } code { font-size: 12px; }
"""


def kst(stamp: str) -> str:
    """DB 의 UTC ISO 시각을 한국 시간 '2026-12-06 21:15:24' 로."""
    try:
        return datetime.fromisoformat(stamp).astimezone(KST).strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        return stamp


def status(row: SessionRow) -> str:
    if row.result:
        return RESULT_LABEL[row.result] + (" (나감)" if row.forfeit else "")
    return "종료됨 (미집계)" if row.expired else "진행 중"


def level_key(row: SessionRow) -> tuple[bool, str]:
    return row.blind, row.level


def level_name(key: tuple[bool, str]) -> str:
    blind, level = key
    return f"{level} (블라인드)" if blind else level


def ordered_levels(rows: list[SessionRow]) -> list[tuple[bool, str]]:
    """서버에 정의된 난이도 순서대로, 지금은 없는 난이도 (예전 판) 는 뒤에 붙인다."""
    known = [(False, level) for level in NORMAL_LEVELS] + [(True, level) for level in BLIND_LEVELS]
    seen = {level_key(row) for row in rows}
    return [key for key in known if key in seen] + sorted(seen - set(known))


def stats_table(rows: list[SessionRow]) -> str:
    counts: dict[tuple[bool, str], Counter] = {}
    for row in rows:
        c = counts.setdefault(level_key(row), Counter())
        c["total"] += 1
        if row.result:
            c["finished"] += 1
            c[row.result] += 1
            c["forfeit"] += row.forfeit
        elif not row.expired:
            c["live"] += 1

    lines = []
    for key in ordered_levels(rows):
        c = counts[key]
        decided = c["human"] + c["ai"]
        rate = f"{c['human'] / decided:.0%}" if decided else "-"
        lines.append(f"<tr><td class=l>{escape(level_name(key))}</td><td>{c['total']}</td><td>{c['live']}</td>"
                     f"<td>{c['finished']}</td><td>{c['human']}</td><td>{c['ai']}</td><td>{c['forfeit']}</td>"
                     f"<td>{c['draw']}</td><td>{rate}</td></tr>")
    return ("<table><tr><th>난이도</th><th>전체</th><th>진행 중</th><th>끝난 판</th><th>사람 승</th>"
            "<th>AI 승</th><th>그중 나감</th><th>무승부</th><th>사람 승률</th></tr>"
            + "".join(lines) + "</table>")


def sessions_table(rows: list[SessionRow]) -> str:
    lines = []
    for row in rows:
        live = row.result is None and not row.expired
        cells = [
            f"<td class=l><code>{escape(row.id[:8])}</code></td>",
            f"<td class=l>{escape(status(row))}</td>",
            f"<td class=l>{escape(level_name(level_key(row)))}</td>",
            f"<td class=l>{STONE.get(row.human, '?')}</td>",
            f"<td>{row.n_moves}</td>",
            f"<td>{row.undos}</td>",
            f"<td>{row.hints if row.blind else '-'}</td>",
            f"<td class=l>{escape(row.model)}</td>",
            f"<td class=l><code>{escape((row.player or '-')[:8])}</code></td>",
            f"<td class=l>{escape(kst(row.created_at))}</td>",
            f"<td class=l>{escape(kst(row.updated_at))}</td>",
        ]
        lines.append(f"<tr{' class=live' if live else ''}>{''.join(cells)}</tr>")
    return ("<table><tr><th>세션</th><th>상태</th><th>난이도</th><th>사람</th><th>수</th><th>무르기</th>"
            "<th>힌트</th><th>모델</th><th>플레이어</th><th>시작 (KST)</th><th>마지막 변화 (KST)</th></tr>"
            + "".join(lines) + "</table>")


def render_admin(rows: list[SessionRow]) -> str:
    live = sum(row.result is None and not row.expired for row in rows)
    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="robots" content="noindex"><meta http-equiv="refresh" content="10">
<title>omok 관리</title><style>{STYLE}</style></head><body>
<h1>세션 현황</h1>
<p class=muted>전체 {len(rows)}판 · 진행 중 {live}판 · 10초마다 새로고침</p>
<h2>난이도별 결과</h2>
{stats_table(rows)}
<p class=muted>끝난 판 = 승패가 정해진 판 + 진 판을 두다 나간 판 (AI 승). 그냥 멈춘 판은 집계에서 뺀다.</p>
<h2>세션 목록</h2>
{sessions_table(rows)}
</body></html>"""
