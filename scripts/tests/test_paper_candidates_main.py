"""paper_candidates: 요약(Gemini)과 main 의 나머지 갈래. site 픽스처로 임시 폴더에서 돈다."""
import json
import logging
from datetime import date

import pytest

import article_draft
import gemini_util
import paper_candidates as pc


def _paper(id, up=1):
    return {"id": id, "title": f"T{id}", "summary": "s", "upvotes": up, "github": None, "day": "2026-12-04"}


def test_latest_covers_end_skips_broken_notes(tmp_path):
    (tmp_path / "a.md").write_text("---\ncovers: [\n---\n", encoding="utf-8")
    (tmp_path / "b.md").write_text("---\ntitle: x\n---\n", encoding="utf-8")
    (tmp_path / "c.md").write_text("---\ncovers: [2026-12-01, not-a-date]\n---\n", encoding="utf-8")
    assert pc.latest_covers_end(tmp_path) is None


def test_pick_top_keeps_higher_upvote_copy():
    got = pc.pick_top([_paper("1", 5), _paper("1", 3), _paper("2", 4)], 5)
    assert [(p["id"], p["upvotes"]) for p in got] == [("1", 5), ("2", 4)]


def test_summarize_normalizes_fields(monkeypatch):
    answer = [{"id": 1, "field": "우주", "what": " 무엇\n을 ", "why": "왜"}, {"id": "2", "field": "LLM"}]
    monkeypatch.setattr(gemini_util, "call_gemini", lambda client, prompt, config=None: json.dumps(answer))
    out = pc.summarize("c", [_paper("1"), _paper("2")])
    assert out == {"1": {"field": "기타", "what": "무엇 을", "why": "왜"}, "2": {"field": "LLM", "what": "", "why": ""}}


def test_main_skips_when_slot_note_exists_or_nothing_new(site, monkeypatch, caplog):
    notes = article_draft.DRAFTS / "papers"
    monkeypatch.setattr(pc, "fetch_hf_day", lambda day: pytest.fail("should not fetch"))
    (notes / "2026-12-04.md").write_text("---\ncovers: [2026-12-01, 2026-12-05]\n---\n", encoding="utf-8")
    with caplog.at_level(logging.INFO):
        pc.main()
    assert "새로 다룰 날짜가 없음" in caplog.text
    (notes / "2026-12-07.md").write_text("x", encoding="utf-8")
    pc.main()


def test_main_no_candidates(site, monkeypatch, caplog):
    monkeypatch.setattr(pc, "fetch_hf_day", lambda day: [])
    with caplog.at_level(logging.INFO):
        pc.main()
    assert "후보 없음" in caplog.text and not list((article_draft.DRAFTS / "papers").glob("*.md"))


def test_main_writes_note_even_when_summary_fails(site, monkeypatch):
    monkeypatch.setattr(pc, "fetch_hf_day", lambda day: [_paper(day.isoformat())])

    def boom(client, papers):
        raise RuntimeError("Gemini 503")

    monkeypatch.setattr(pc, "summarize", boom)
    pc.main()
    text = (article_draft.DRAFTS / "papers" / "2026-12-07.md").read_text(encoding="utf-8")
    assert text.startswith("---\ncovers: [2026-12-03, 2026-12-05]\n---\n") and text.count("- [ ] ▲1 ") == 3


def test_main_dry_run_writes_nothing(site, monkeypatch, caplog):
    monkeypatch.setattr(article_draft, "DRY_RUN", True)
    monkeypatch.setattr(pc, "fetch_hf_day", lambda day: [_paper("2612.00001")])
    monkeypatch.setattr(pc, "summarize", lambda client, papers: {})
    with caplog.at_level(logging.INFO):
        pc.main()
    assert "[DRY_RUN]" in caplog.text and not (article_draft.DRAFTS / "papers" / "2026-12-07.md").exists()


def test_slot_date_examples():
    assert pc.slot_date(date(2026, 12, 9)) == date(2026, 12, 7)
