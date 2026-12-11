import pytest
from datetime import date, datetime

from paper_candidates import (latest_covers_end, note_window, pick_top,
                              render_note)


def test_note_window_monday_after_thursday():
    assert note_window(date(2026, 12, 7), date(2026, 12, 1)) == (date(2026, 12, 2), date(2026, 12, 5))


def test_note_window_first_run():
    assert note_window(date(2026, 12, 7), None) == (date(2026, 12, 3), date(2026, 12, 5))


def test_note_window_nothing_new():
    assert note_window(date(2026, 12, 7), date(2026, 12, 5)) is None


def test_pick_top_dedupes():
    ps = [{"id": "a", "upvotes": 5}, {"id": "b", "upvotes": 9}, {"id": "a", "upvotes": 7}]
    assert [p["id"] for p in pick_top(ps, 12)] == ["b", "a"]
    assert pick_top(ps, 12)[1]["upvotes"] == 7


def test_render_note_format():
    text = render_note(date(2026, 12, 3), date(2026, 12, 5),
                       [{"id": "2612.00001", "title": "T", "upvotes": 231, "github": "https://github.com/x/y"}],
                       {"2612.00001": {"field": "LLM", "what": "무엇", "why": "왜"}})
    assert text.startswith("---\ncovers: [2026-12-03, 2026-12-05]\n---\n# 논문 후보 2026-12-03 ~ 12-05\n")
    assert "- [ ] ▲231 `LLM` [T](https://arxiv.org/abs/2612.00001) · [code](https://github.com/x/y)\n  무엇\n  왜\n" in text


def test_render_note_without_blurbs():
    text = render_note(date(2026, 12, 3), date(2026, 12, 5),
                       [{"id": "2612.00001", "title": "T", "upvotes": 3, "github": None}], {})
    assert "- [ ] ▲3 [T](https://arxiv.org/abs/2612.00001)\n" in text and "code" not in text


def test_render_note_escapes_brackets():
    text = render_note(date(2026, 12, 3), date(2026, 12, 5),
                       [{"id": "2612.00001", "title": "A [B] C", "upvotes": 1, "github": None}], {})
    assert "[A \\[B\\] C](https://arxiv.org/abs/2612.00001)" in text


def test_latest_covers_end(tmp_path):
    assert latest_covers_end(tmp_path / "nope") is None
    (tmp_path / "a.md").write_text("---\ncovers: [2026-11-28, 2026-12-01]\n---\n# x\n", encoding="utf-8")
    (tmp_path / "b.md").write_text("---\ncovers: [2026-12-02, 2026-12-05]\n---\n# y\n", encoding="utf-8")
    (tmp_path / "c.md").write_text("no front matter\n", encoding="utf-8")
    assert latest_covers_end(tmp_path) == date(2026, 12, 5)


def test_main_aborts_without_note_when_a_day_fails(tmp_path, monkeypatch):
    import pytest

    import article_draft
    import paper_candidates as pc

    monkeypatch.setattr(article_draft, "DRAFTS", tmp_path)
    monkeypatch.setattr(article_draft, "DRY_RUN", False)
    monkeypatch.setattr(article_draft, "now_kst", datetime(2026, 12, 7, 9, 0, tzinfo=article_draft.KST))

    def fake(day):
        if day == date(2026, 12, 4):
            raise RuntimeError("HF 503")
        return [{"id": "2612.00001", "title": "T", "summary": "s", "upvotes": 1, "github": None, "day": str(day)}]

    monkeypatch.setattr(pc, "fetch_hf_day", fake)
    with pytest.raises(SystemExit) as e:
        pc.main()
    assert e.value.code == 1
    assert not (tmp_path / "papers").exists()


def test_slot_date_maps_late_runs_to_monday_or_thursday():
    from paper_candidates import slot_date

    assert slot_date(date(2026, 12, 10)) == date(2026, 12, 10)  # 목
    assert slot_date(date(2026, 12, 11)) == date(2026, 12, 10)  # 금 → 목 회차
    assert slot_date(date(2026, 12, 13)) == date(2026, 12, 10)  # 일 → 목 회차
    assert slot_date(date(2026, 12, 14)) == date(2026, 12, 14)  # 월
    assert slot_date(date(2026, 12, 16)) == date(2026, 12, 14)  # 수 → 월 회차


def test_main_late_run_skips_when_slot_note_exists(tmp_path, monkeypatch):
    import article_draft
    import paper_candidates as pc

    (tmp_path / "papers").mkdir()
    (tmp_path / "papers" / "2026-12-10.md").write_text("---\ncovers: [2026-12-06, 2026-12-08]\n---\n", encoding="utf-8")
    monkeypatch.setattr(article_draft, "DRAFTS", tmp_path)
    monkeypatch.setattr(article_draft, "now_kst", datetime(2026, 12, 11, 1, 50, tzinfo=article_draft.KST))
    monkeypatch.setattr(pc, "fetch_hf_day", lambda day: pytest.fail("should not fetch"))
    pc.main()
    assert sorted(p.name for p in (tmp_path / "papers").iterdir()) == ["2026-12-10.md"]
