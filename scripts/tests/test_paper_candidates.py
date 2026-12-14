import pytest
from datetime import date, datetime

from paper_candidates import note_window, pick_top, render_note, slot_date


def test_note_window_monday_covers_last_thu_to_sat():
    assert note_window(date(2026, 12, 14)) == (date(2026, 12, 10), date(2026, 12, 12))


def test_note_window_thursday_covers_mon_to_wed():
    assert note_window(date(2026, 12, 17)) == (date(2026, 12, 14), date(2026, 12, 16))


@pytest.mark.parametrize("today, expected", [
    (date(2026, 12, 15), (date(2026, 12, 10), date(2026, 12, 12))),  # 화요일에 늦게 돌아도 월 회차 기간
    (date(2026, 12, 20), (date(2026, 12, 14), date(2026, 12, 16))),  # 일요일에 늦게 돌아도 목 회차 기간
])
def test_note_window_same_for_late_runs(today, expected):
    assert note_window(slot_date(today)) == expected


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
