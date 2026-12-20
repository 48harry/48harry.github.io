"""paper_candidates: 요약 부품과 Duet 경로(prepare/finalize). site 픽스처로 임시 폴더에서 돈다."""
import json
import logging
from datetime import date

import pytest

import article_draft
import paper_candidates as pc


def _paper(id, up=1):
    return {"id": id, "title": f"T{id}", "summary": "s", "upvotes": up, "github": None, "day": "2026-12-04"}


def test_pick_top_keeps_higher_upvote_copy():
    got = pc.pick_top([_paper("1", 5), _paper("1", 3), _paper("2", 4)], 5)
    assert [(p["id"], p["upvotes"]) for p in got] == [("1", 5), ("2", 4)]


def test_summary_prompt_lists_papers():
    prompt = pc.summary_prompt([_paper("1"), _paper("2")])
    assert "id: 1\n제목: T1\n초록: s" in prompt and "id: 2" in prompt and ", ".join(pc.FIELDS) in prompt


def test_normalize_blurbs_normalizes_fields():
    answer = [{"id": 1, "field": "우주", "what": " 무엇\n을 ", "why": "왜"}, {"id": "2", "field": "LLM"}]
    out = pc.normalize_blurbs(answer)
    assert out == {"1": {"field": "기타", "what": "무엇 을", "why": "왜"}, "2": {"field": "LLM", "what": "", "why": ""}}


def test_prepare_ignores_older_notes_and_uses_fixed_window(site, monkeypatch):
    notes = article_draft.DRAFTS / "papers"
    (notes / "2026-12-04.md").write_text("---\ncovers: [2026-12-01, 2026-12-05]\n---\n", encoding="utf-8")
    days: list[date] = []
    monkeypatch.setattr(pc, "fetch_hf_day", lambda day: days.append(day) or [])
    assert pc.prepare() == []
    assert days == [date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 5)]  # 월 회차: 지난주 목~토


def test_slot_date_examples():
    assert pc.slot_date(date(2026, 12, 9)) == date(2026, 12, 7)


# ---- Duet 경로: prepare → result.json → finalize ----

import duet_work


def _prepared(site, monkeypatch, papers=None):
    monkeypatch.setattr(pc, "fetch_hf_day", lambda day: papers if papers is not None else [_paper(day.isoformat(), 2)])
    return pc.prepare()


def test_prepare_writes_task_prompt_schema(site, monkeypatch):
    folders = _prepared(site, monkeypatch, [_paper("2612.00001", 5)])
    assert folders == [site / ".duet_work" / "candidates" / "2026-12-07"]
    task = duet_work.read_task(folders[0])
    assert task["run_date"] == "2026-12-07" and (task["start"], task["end"]) == ("2026-12-03", "2026-12-05")
    assert task["papers"] == [{"id": "2612.00001", "title": "T2612.00001", "summary": "s", "upvotes": 5, "github": None}]
    prompt = (folders[0] / "prompt.md").read_text(encoding="utf-8")
    assert prompt.startswith(pc.summary_prompt([_paper("2612.00001")]).rstrip()) and "result.json" in prompt
    schema = json.loads((folders[0] / "schema.json").read_text(encoding="utf-8"))
    assert schema["type"] == "array" and schema["items"]["properties"]["field"]["enum"] == pc.FIELDS


def test_prepare_clears_old_folders_and_skips_existing_note(site, monkeypatch):
    old = duet_work.new_folder("candidates", "2026-11-30")
    (article_draft.DRAFTS / "papers" / "2026-12-07.md").write_text("x", encoding="utf-8")
    monkeypatch.setattr(pc, "fetch_hf_day", lambda day: pytest.fail("should not fetch"))
    assert pc.prepare() == [] and not old.exists()


def test_prepare_fetch_failure_writes_nothing(site, monkeypatch, caplog):
    def fake(day):
        raise RuntimeError("HF 503")

    monkeypatch.setattr(pc, "fetch_hf_day", fake)
    with caplog.at_level(logging.INFO):
        assert pc.prepare() == []  # 예외로 끝나지 않고 다음 실행에서 재시도
    assert "다음 실행에서 재시도" in caplog.text and duet_work.folders("candidates") == []


def test_prepare_no_candidates(site, monkeypatch):
    assert _prepared(site, monkeypatch, []) == []


def _note():
    return (article_draft.DRAFTS / "papers" / "2026-12-07.md").read_text(encoding="utf-8")


def test_finalize_with_result(site, monkeypatch):
    [folder] = _prepared(site, monkeypatch)
    result = [{"id": "2026-12-03", "field": "LLM", "what": "무엇 ", "why": "왜"},
              {"id": "모르는id", "field": "LLM", "what": "x", "why": "y"},
              {"id": "2026-12-04", "field": "우주", "what": "a", "why": "b"}]
    (folder / "result.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    assert pc.finalize() == ["2026-12-07.md"]
    text = _note()
    assert "`LLM` [T2026-12-03]" in text and "  무엇\n  왜\n" in text
    assert "`기타` [T2026-12-04]" in text and "모르는id" not in text and "x\n" not in text
    assert not folder.exists()


def test_finalize_bad_result_writes_note_without_summary(site, monkeypatch, caplog):
    [folder] = _prepared(site, monkeypatch)
    (folder / "result.json").write_text('[{"id": "2026-12-03"}]', encoding="utf-8")
    with caplog.at_level(logging.INFO):
        pc.finalize()
    assert "형식 오류" in caplog.text and "- [ ] ▲2 [T2026-12-03]" in _note()


def test_finalize_missing_result(site, monkeypatch, caplog):
    _prepared(site, monkeypatch)
    with caplog.at_level(logging.INFO):
        pc.finalize()
    assert "result.json이 없음" in caplog.text and _note().count("- [ ] ▲2 ") == 3


def test_finalize_skip(site, monkeypatch, caplog):
    [folder] = _prepared(site, monkeypatch)
    (folder / "skip.txt").write_text("초록이 비어 있음", encoding="utf-8")
    with caplog.at_level(logging.INFO):
        pc.finalize()
    assert "요약 건너뜀(초록이 비어 있음)" in caplog.text and _note().count("- [ ] ") == 3


def test_finalize_keeps_existing_note(site, monkeypatch):
    [folder] = _prepared(site, monkeypatch)
    (article_draft.DRAFTS / "papers" / "2026-12-07.md").write_text("사용자 체크", encoding="utf-8")
    (folder / "result.json").write_text("[]", encoding="utf-8")
    assert pc.finalize() == [] and _note() == "사용자 체크" and not folder.exists()


def test_finalize_dry_run_keeps_folder(site, monkeypatch, caplog):
    [folder] = _prepared(site, monkeypatch)
    (folder / "result.json").write_text("[]", encoding="utf-8")
    monkeypatch.setattr(article_draft, "DRY_RUN", True)
    with caplog.at_level(logging.INFO):
        pc.finalize()
    assert "[DRY_RUN]" in caplog.text and folder.exists()
    assert not (article_draft.DRAFTS / "papers" / "2026-12-07.md").exists()


def test_finalize_nothing(site):
    assert pc.finalize() == []
