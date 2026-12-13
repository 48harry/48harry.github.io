"""paper_review: 남은 갈래(대상 고르기·그림·지시문). 네트워크 없이 확인한다."""
import logging

import article_draft
import paper_review as pr


def test_first_id_and_is_review_edge_cases():
    assert pr._first_id("https://example.com/x 와 아무것도") is None
    assert pr._is_review("front 없음") is False
    assert pr._is_review("---\ntags: [\n---\n") is False
    assert pr._is_review('---\ntags: "paper-review"\n---\n') is True


def test_reviewed_ids_ignores_lines_without_ids():
    review = '---\ntags: ["paper-review"]\n---\n논문 : 링크 없음\n논문 : [arXiv](https://arxiv.org/abs/2612.00007)\n'
    no_line = '---\ntags: ["paper-review"]\n---\n본문만\n'
    status = ["- 2026-12-05 ✅ 초안: [[t]] ← https://arxiv.org/abs/2612.00009"]
    assert pr.reviewed_ids([review, no_line], status) == {"2612.00007"}


def test_review_prompt_lists_figures_or_falls_back():
    meta = {"id": "2612.00001", "title": "T", "authors": ["A"], "published": "2026-12-01", "comment": "ICLR 2027"}
    with_figs = pr.review_prompt(meta, [{"n": 2, "caption": "구조"}], ["LLM"])
    assert "- Figure 2: 구조" in with_figs and "2612.00001" in with_figs
    assert "HTML 판이 없어" in pr.review_prompt(meta, [], [])


def test_fetch_figure_dry_run_and_failure(site, monkeypatch, caplog):
    fig = {"n": 1, "src": "https://arxiv.org/html/2612.00001v1/a.png", "caption": "c"}
    monkeypatch.setattr(pr, "download", lambda url, n: b"data")
    monkeypatch.setattr(article_draft, "DRY_RUN", True)
    with caplog.at_level(logging.INFO):
        assert pr.fetch_figure("2612.00001", fig) == "/assets/img/papers/2612.00001/fig1.png"
    assert "그림 저장 생략" in caplog.text and not (site / "assets").exists()
    monkeypatch.setattr(article_draft, "DRY_RUN", False)
    assert pr.fetch_figure("2612.00001", fig) is None  # b"data" 는 그림이 아니라 저장 실패
