"""주 2회 논문 후보 노트

Hugging Face Daily Papers에서 지난 며칠의 화제 논문을 모아 _drafts/papers/<날짜>.md 노트를 만든다.
봇은 노트를 만들 때만 쓰고, 이미 있는 노트는 건드리지 않는다(체크 상태는 사용자 몫).
"""
import json
import logging
import re
from datetime import date, timedelta
from pathlib import Path

import yaml

import article_draft
from paper_ids import abs_url
from paper_sources import fetch_hf_day

log = logging.getLogger(__name__)

CANDIDATES_PER_NOTE = 12
FIELDS = ["LLM", "에이전트", "비전", "멀티모달", "생성 모델", "로보틱스", "시스템", "강화학습", "기타"]

SUMMARY_SCHEMA = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "id": {"type": "STRING"},
            "field": {"type": "STRING", "enum": FIELDS},
            "what": {"type": "STRING"},
            "why": {"type": "STRING"},
        },
        "required": ["id", "field", "what", "why"],
    },
}


NOTE_WEEKDAYS = (0, 3)  # 월, 목


def slot_date(today: date) -> date:
    """오늘 이전(포함) 가장 가까운 월·목. GitHub 예약 실행이 하루를 넘겨 밀려도 그 회차의 노트로 친다"""
    return today - timedelta(days=min((today.weekday() - w) % 7 for w in NOTE_WEEKDAYS))


def note_window(run_date: date, prev_end: date | None):
    end = run_date - timedelta(days=2)
    start = prev_end + timedelta(days=1) if prev_end else end - timedelta(days=2)
    return (start, end) if start <= end else None


def latest_covers_end(notes_dir: Path):
    ends = []
    if not Path(notes_dir).is_dir():
        return None
    for f in Path(notes_dir).glob("*.md"):
        parts = article_draft.split_front(f.read_text(encoding="utf-8"))
        if not parts:
            continue
        try:
            covers = (yaml.safe_load(parts[0]) or {}).get("covers")
            ends.append(date.fromisoformat(str(covers[1])))
        except (yaml.YAMLError, AttributeError, TypeError, IndexError, ValueError):
            continue
    return max(ends) if ends else None


def pick_top(papers: list, n: int) -> list:
    best = {}
    for p in papers:
        cur = best.get(p["id"])
        if cur is None or p["upvotes"] > cur["upvotes"]:
            best[p["id"]] = p
    return sorted(best.values(), key=lambda p: (-p["upvotes"], p["id"]))[:n]


def summarize(client, papers: list) -> dict:
    from google.genai import types
    from gemini_util import call_gemini

    listing = "\n\n".join(
        f"id: {p['id']}\n제목: {p['title']}\n초록: {p['summary']}" for p in papers
    )
    prompt = f"""아래 논문들을 한국어로 소개하는 짧은 메모를 만들어줘. 논문마다 JSON 객체 하나씩, 배열로 답해.

[필드]
- id: 입력의 id 그대로
- field: {", ".join(FIELDS)} 중 하나
- what: 무엇을 했는지 한국어 한 문장
- why: 왜 볼 만한지 한국어 한 문장
- what과 why는 초록에 적힌 내용만 쓰고, 초록에 없는 내용은 지어내지 말 것.

[논문]
{listing}
"""
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=SUMMARY_SCHEMA,
    )
    out = {}
    for item in json.loads(call_gemini(client, prompt, config=config)):
        field = item.get("field")
        out[str(item["id"])] = {
            "field": field if field in FIELDS else "기타",
            "what": " ".join(str(item.get("what", "")).split()),
            "why": " ".join(str(item.get("why", "")).split()),
        }
    return out


def _esc(title: str) -> str:
    return " ".join(title.split()).replace("[", "\\[").replace("]", "\\]")


def render_note(start: date, end: date, papers: list, blurbs: dict) -> str:
    lines = [
        "---",
        f"covers: [{start.isoformat()}, {end.isoformat()}]",
        "---",
        f"# 논문 후보 {start.isoformat()} ~ {end.strftime('%m-%d')}",
        "체크하면 다음 동기화 때 리뷰 초안이 _drafts/에 생겨요. 이 노트는 봇이 다시 건드리지 않아요.",
        "",
    ]
    for p in papers:
        b = blurbs.get(p["id"])
        line = f"- [ ] ▲{p['upvotes']} "
        if b:
            line += f"`{b['field']}` "
        line += f"[{_esc(p['title'])}]({abs_url(p['id'])})"
        if p.get("github"):
            line += f" · [code]({p['github']})"
        lines.append(line)
        if b:
            lines.append(f"  {b['what']}")
            lines.append(f"  {b['why']}")
    return "\n".join(lines) + "\n"


def main():
    notes_dir = article_draft.DRAFTS / "papers"
    run_date = slot_date(article_draft.now_kst.date())
    note = notes_dir / f"{run_date.isoformat()}.md"
    if note.exists():
        log.info(f"이번 회차({run_date}) 노트가 이미 있음: {note.name}")
        return
    win = note_window(run_date, latest_covers_end(notes_dir))
    if win is None:
        log.info("새로 다룰 날짜가 없음")
        return
    start, end = win
    log.info(f"창: {start} ~ {end}")

    papers = []
    failed = []
    day = start
    while day <= end:
        try:
            got = fetch_hf_day(day)
        except Exception as e:
            log.warning(f"  {day} 가져오기 실패: {e}")
            failed.append(day)
            got = []
        log.info(f"  {day}: {len(got)}편")
        papers += got
        day += timedelta(days=1)
    if failed:
        # 노트를 쓰면 covers에 실패한 날이 들어가 영영 다시 안 가져오므로, 쓰지 않고 실패로 끝낸다
        log.warning(f"가져오기 실패한 날 {[d.isoformat() for d in failed]}: 노트를 쓰지 않음, 다음 실행에서 재시도")
        raise SystemExit(1)
    top = pick_top(papers, CANDIDATES_PER_NOTE)
    if not top:
        log.info("후보 없음")
        return

    try:
        from gemini_util import make_client
        blurbs = summarize(make_client(), top)
    except Exception as e:
        log.warning(f"요약 실패, 요약 없이 진행: {type(e).__name__}: {e}")
        blurbs = {}

    text = render_note(start, end, top, blurbs)
    if article_draft.DRY_RUN:
        log.info(f"[DRY_RUN] {note}\n{text}")
        return
    notes_dir.mkdir(parents=True, exist_ok=True)
    note.write_text(text, encoding="utf-8", newline="\n")
    log.info(f"노트 작성: {note}")


if __name__ == "__main__":
    from logsetup import setup_logging

    setup_logging()
    main()
