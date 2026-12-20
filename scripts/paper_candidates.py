"""주 2회 논문 후보 노트

Hugging Face Daily Papers에서 지난 며칠의 화제 논문을 모아 _drafts/papers/<날짜>.md 노트를 만든다.
봇은 노트를 만들 때만 쓰고, 이미 있는 노트는 건드리지 않는다(체크 상태는 사용자 몫).
요약은 Duet 예약 실행이 쓴다(prepare → Duet 이 result.json 작성 → finalize, docs/duet-runs.md).
main()은 옮기는 동안 남겨 둔 GitHub Actions + Gemini 경로다.
"""
import json
import logging
import re
import shutil
from datetime import date, timedelta

import article_draft
import duet_work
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


def note_window(run_date: date) -> tuple[date, date]:
    """회차 날짜(월·목)로 노트가 다룰 기간을 정한다. 월요일 회차는 지난주 목~토, 목요일 회차는 이번 주 월~수.
    회차 날짜만 보고 정하므로 수동 실행이나 늦게 돈 실행도 같은 기간을 다룬다"""
    if run_date.weekday() == 0:
        return run_date - timedelta(days=4), run_date - timedelta(days=2)
    return run_date - timedelta(days=3), run_date - timedelta(days=1)


def pick_top(papers: list, n: int) -> list:
    best = {}
    for p in papers:
        cur = best.get(p["id"])
        if cur is None or p["upvotes"] > cur["upvotes"]:
            best[p["id"]] = p
    return sorted(best.values(), key=lambda p: (-p["upvotes"], p["id"]))[:n]


def summary_prompt(papers: list) -> str:
    """논문 요약 지시문. Gemini 호출(summarize)과 Duet 작업 폴더(prepare)가 같은 문구를 쓴다"""
    listing = "\n\n".join(
        f"id: {p['id']}\n제목: {p['title']}\n초록: {p['summary']}" for p in papers
    )
    return f"""아래 논문들을 한국어로 소개하는 짧은 메모를 만들어줘. 논문마다 JSON 객체 하나씩, 배열로 답해.

[필드]
- id: 입력의 id 그대로
- field: {", ".join(FIELDS)} 중 하나
- what: 무엇을 했는지 한국어 한 문장
- why: 왜 볼 만한지 한국어 한 문장
- what과 why는 초록에 적힌 내용만 쓰고, 초록에 없는 내용은 지어내지 말 것.
- 문장은 "~한다", "~이다" 같은 평서형 어미로 끝낼 것. "~함", "~임", "~됨" 같은 명사형 종결은 쓰지 말 것.

[논문]
{listing}
"""


def normalize_blurbs(items: list, ids: set[str] | None = None) -> dict:
    """요약 응답을 {id: {field, what, why}} 로 정리한다. 모르는 field 는 기타, ids 에 없는 id 는 버린다"""
    out = {}
    for item in items:
        id = str(item["id"])
        if ids is not None and id not in ids:
            continue
        field = item.get("field")
        out[id] = {
            "field": field if field in FIELDS else "기타",
            "what": " ".join(str(item.get("what", "")).split()),
            "why": " ".join(str(item.get("why", "")).split()),
        }
    return out


def summarize(client, papers: list) -> dict:
    from google.genai import types
    from gemini_util import call_gemini

    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=SUMMARY_SCHEMA,
    )
    return normalize_blurbs(json.loads(call_gemini(client, summary_prompt(papers), config=config)))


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


def collect(run_date: date) -> tuple[date, date, list] | None:
    """회차 날짜의 후보를 모은다. 하루라도 가져오기에 실패하면 None(노트를 쓰면 covers 에 실패한 날이 들어가
    영영 다시 안 가져오므로 쓰지 않고 다음 실행에서 재시도)"""
    start, end = note_window(run_date)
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
        log.warning(f"가져오기 실패한 날 {[d.isoformat() for d in failed]}: 노트를 쓰지 않음, 다음 실행에서 재시도")
        return None
    return start, end, pick_top(papers, CANDIDATES_PER_NOTE)


def note_path(run_date: date):
    return article_draft.DRAFTS / "papers" / f"{run_date.isoformat()}.md"


def write_note(note, text: str) -> None:
    if article_draft.DRY_RUN:
        log.info(f"[DRY_RUN] {note}\n{text}")
        return
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(text, encoding="utf-8", newline="\n")
    log.info(f"노트 작성: {note}")


JOB = "candidates"


def prepare() -> list:
    """Duet 실행용: 이번 회차 노트가 없으면 후보를 모아 .duet_work/candidates/<회차 날짜>/ 를 만든다"""
    duet_work.clear(JOB)
    run_date = slot_date(article_draft.now_kst.date())
    if note_path(run_date).exists():
        log.info(f"이번 회차({run_date}) 노트가 이미 있음")
        return []
    got = collect(run_date)
    if got is None:
        return []
    start, end, top = got
    if not top:
        log.info("후보 없음")
        return []
    folder = duet_work.new_folder(JOB, run_date.isoformat())
    task = {"run_date": run_date.isoformat(), "start": start.isoformat(), "end": end.isoformat(),
            "papers": [{k: p.get(k) for k in ("id", "title", "summary", "upvotes", "github")} for p in top]}
    duet_work.write_task(folder, task, summary_prompt(top), duet_work.to_json_schema(SUMMARY_SCHEMA))
    return [folder]


def finalize() -> list[str]:
    """Duet 실행용: result.json 으로 요약을 붙여 노트를 쓴다. 요약이 없거나 틀리면 요약 없이 쓴다. 쓴 노트 이름 목록"""
    written = []
    for folder in duet_work.folders(JOB):
        task = duet_work.read_task(folder)
        run_date = date.fromisoformat(task["run_date"])
        papers = task["papers"]
        blurbs: dict = {}
        try:
            data = duet_work.read_result(folder)
            if isinstance(data, duet_work.Skipped):
                log.warning(f"요약 건너뜀({data.reason}), 요약 없이 진행")
            else:
                # 모르는 field 는 normalize_blurbs 가 기타로 바꾸므로 enum 은 검사하지 않는다(check 단계에서는 경고)
                lenient = duet_work.to_json_schema(SUMMARY_SCHEMA)
                del lenient["items"]["properties"]["field"]["enum"]
                errors = duet_work.validate(data, lenient)
                if errors:
                    raise RuntimeError("형식 오류: " + "; ".join(errors[:5]))
                blurbs = normalize_blurbs(data, {p["id"] for p in papers})  # type: ignore[arg-type]
        except RuntimeError as e:
            log.warning(f"요약 실패, 요약 없이 진행: {e}")
        note = note_path(run_date)
        if note.exists():
            log.info(f"노트가 이미 있음, 건드리지 않음: {note.name}")
        else:
            write_note(note, render_note(date.fromisoformat(task["start"]), date.fromisoformat(task["end"]),
                                         papers, blurbs))
            written.append(note.name)
        if not article_draft.DRY_RUN:
            shutil.rmtree(folder)
    return written


def main():
    """GitHub Actions(Gemini) 경로. Duet 으로 옮기는 동안 수동 실행용으로만 남겨 둔다"""
    run_date = slot_date(article_draft.now_kst.date())
    note = note_path(run_date)
    if note.exists():
        log.info(f"이번 회차({run_date}) 노트가 이미 있음: {note.name}")
        return
    got = collect(run_date)
    if got is None:
        raise SystemExit(1)
    start, end, top = got
    if not top:
        log.info("후보 없음")
        return

    try:
        from gemini_util import make_client
        blurbs = summarize(make_client(), top)
    except Exception as e:
        log.warning(f"요약 실패, 요약 없이 진행: {type(e).__name__}: {e}")
        blurbs = {}

    write_note(note, render_note(start, end, top, blurbs))


if __name__ == "__main__":
    from logsetup import setup_logging

    setup_logging()
    main()
