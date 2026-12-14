"""paper_review 준비(prepare)·마무리(finalize) 단계. 네트워크 없이 가짜 함수로 확인한다."""
import json
import logging
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

import article_draft
import paper_review as pr
from test_paper_review import _png, make_pdf

GOOD_BODY = ("### 배경\n\n맥락\n\n### 문제 정의\n\n한계\n\n### 핵심 아이디어\n\n직관\n\n{{FIG:1}}\n\n"
             "### 방법\n\n수식\n\n### 실험 결과\n\n결과\n\n{{FIG:2}}\n\n### 한계와 열린 질문\n\n의문\n\n"
             "### 마치면서\n\n<!-- ✏️ 내 생각 -->")


def good_review(**over: Any) -> dict[str, Any]:
    data: dict[str, Any] = {"title": "ignored", "description": "설명", "tags": ["LLM", "없는태그"],
                            "body": GOOD_BODY,
                            "figures": [{"n": 1, "caption": "전체 구조"}, {"n": 2, "caption": "주요 결과"},
                                        {"n": 3, "caption": "안 씀"}]}
    data.update(over)
    return data


@pytest.fixture
def fake_net(site, monkeypatch):
    """arXiv 메타·그림·다운로드를 가짜로. 2612.00003은 메타 단계에서 실패한다"""
    figs = [{"n": 1, "src": "https://arxiv.org/html/2612.00001v1/arch.png", "caption": "Arch"},
            {"n": 2, "src": "https://example.com/x.png", "caption": "Results"}]
    downloads: list[str] = []

    def meta(id):
        if id == "2612.00003":
            raise RuntimeError("arXiv 503")
        return {"id": id + "v2", "title": f"Paper {id}", "authors": ["A", "B"], "published": "2026-12-01",
                "comment": None}

    def download(url, max_bytes):
        downloads.append(url)
        return make_pdf(["Intro", "Method"]) if "/pdf/" in url else _png(2000, 1000)

    monkeypatch.setattr(pr, "fetch_arxiv_meta", meta)
    monkeypatch.setattr(pr, "fetch_figures", lambda id: figs)
    monkeypatch.setattr(pr, "download", download)
    monkeypatch.setattr(article_draft, "article_tags", lambda: ["LLM", "에이전트"])
    return downloads


def _inbox(site, ids):
    (site / "_drafts" / "_inbox.md").write_text("".join(f"https://arxiv.org/abs/{i}\n" for i in ids),
                                                encoding="utf-8")


def test_prepare_makes_work_folders_and_records_failures(site, fake_net):
    (site / "_drafts" / "papers" / "2026-12-07.md").write_text(
        "- [x] ▲9 [A](https://arxiv.org/abs/2612.00001)\n- [ ] [B](https://arxiv.org/abs/2612.00002)\n",
        encoding="utf-8")
    _inbox(site, ["2612.00003", "2612.00004", "2612.00005"])
    (site / ".review_work" / "old").mkdir(parents=True)  # 지난 실행의 찌꺼기는 지운다

    folders = pr.prepare()

    assert [f.name for f in folders] == ["2612.00001", "2612.00004"]
    assert not (site / ".review_work" / "old").exists()
    folder = folders[0]
    assert sorted(p.name for p in folder.iterdir()) == ["appendix.txt", "paper.pdf", "paper.txt", "prompt.md",
                                                       "review.schema.json", "task.json"]
    task = json.loads((folder / "task.json").read_text(encoding="utf-8"))
    assert task["id"] == "2612.00001" and task["meta"]["id"] == "2612.00001"
    assert task["known_tags"] == ["LLM", "에이전트"] and task["figures"][0]["n"] == 1
    assert "=== 1쪽 ===\nIntro" in (folder / "paper.txt").read_text(encoding="utf-8")
    prompt = (folder / "prompt.md").read_text(encoding="utf-8")
    assert "review.json" in prompt and "skip.txt" in prompt and "- Figure 1: Arch" in prompt
    assert json.loads((folder / "review.schema.json").read_text(encoding="utf-8")) == pr.REVIEW_SCHEMA
    status = (site / "_drafts" / "_status.md").read_text(encoding="utf-8")
    assert "❌ 논문 실패 (1/3): https://arxiv.org/abs/2612.00003 — arXiv 503" in status


def test_prepare_nothing_to_do_and_daily_cap(site, fake_net, monkeypatch):
    assert pr.prepare() == []
    _inbox(site, ["2612.00001"])
    (site / "_drafts" / "_status.md").write_text(
        "# x\n\n- 2026-12-07 08:00 📄 논문 초안: [[a]] ← https://arxiv.org/abs/2612.00008\n"
        "- 2026-12-07 08:00 📄 논문 초안: [[b]] ← https://arxiv.org/abs/2612.00009\n", encoding="utf-8")
    assert pr.prepare() == [] and not fake_net
    monkeypatch.setattr(article_draft, "now_kst", article_draft.now_kst + timedelta(days=1))
    assert [f.name for f in pr.prepare()] == ["2612.00001"]


def test_prepare_one_permanent_and_non_pdf(site, monkeypatch):
    monkeypatch.setattr(pr, "fetch_arxiv_meta", lambda id: {"id": id, "title": "T", "authors": []})
    monkeypatch.setattr(pr, "fetch_figures", lambda id: [])

    def too_large(url, n):
        raise pr.TooLarge(300 * 1024 * 1024)

    monkeypatch.setattr(pr, "download", too_large)
    with pytest.raises(pr.PermanentFailure, match="300MB"):
        pr.prepare_one("2612.00001", [])
    monkeypatch.setattr(pr, "download", lambda url, n: b"<html>")
    with pytest.raises(RuntimeError, match="PDF가 아님"):
        pr.prepare_one("2612.00001", [])


def test_prepare_marks_permanent_failure_three_of_three(site, monkeypatch):
    _inbox(site, ["2612.00001"])
    monkeypatch.setattr(article_draft, "article_tags", lambda: [])

    def boom(id, tags):
        raise pr.PermanentFailure("PDF가 너무 큼(300MB) — 직접 작성 필요")

    monkeypatch.setattr(pr, "prepare_one", boom)
    assert pr.prepare() == []
    assert "❌ 논문 실패 (3/3)" in (site / "_drafts" / "_status.md").read_text(encoding="utf-8")


def test_extract_text_handles_broken_pdf(caplog):
    with caplog.at_level(logging.WARNING):
        assert pr.extract_text(b"%PDF-broken") == ""
    assert "텍스트 추출 실패" in caplog.text


def _prepared(site, fake_net, ids=("2612.00001",)):
    _inbox(site, ids)
    return pr.prepare()


def test_finalize_writes_draft_and_cleans_up(site, fake_net):
    [folder] = _prepared(site, fake_net)
    (folder / "review.json").write_text(json.dumps(good_review(), ensure_ascii=False), encoding="utf-8")

    status = pr.finalize()

    assert status == ["- 2026-12-07 09:00 📄 논문 초안: [[paper-2612-00001]] ← https://arxiv.org/abs/2612.00001"]
    text = (site / "_drafts" / "paper-2612-00001.md").read_text(encoding="utf-8")
    assert 'title: "Paper 2612.00001"' in text and 'tags: ["paper-review", "LLM"]' in text
    assert "논문 : [arXiv 2612.00001](https://arxiv.org/abs/2612.00001)" in text
    assert "![Figure 1](/assets/img/papers/2612.00001/fig1.png)\n*Figure 1. 전체 구조 (출처: 논문)*" in text
    assert "<!-- 🖼 Figure 2: 주요 결과 — 직접 붙여넣기 -->" in text
    with Image.open(site / "assets/img/papers/2612.00001/fig1.png") as img:
        assert img.width == 1600
    assert not any("example.com" in u for u in fake_net)
    assert not folder.exists()
    assert pr.finalize() == []  # 다시 돌면 할 일 없음
    assert pr.prepare() == []  # 📄 기록이 있어 다시 고르지 않음


@pytest.mark.parametrize("setup, reason", [
    (lambda f: None, "review.json이 없음"),
    (lambda f: (f / "review.json").write_text("{", encoding="utf-8"), "JSON이 아님"),
    (lambda f: (f / "review.json").write_text(json.dumps({"title": "T"}), encoding="utf-8"), "빠진 항목"),
    (lambda f: (f / "skip.txt").write_text("PDF가 스캔본이라 못 읽음\n", encoding="utf-8"), "건너뜀: PDF가 스캔본"),
    (lambda f: (f / "skip.txt").write_text("", encoding="utf-8"), "이유 없음"),
])
def test_finalize_records_failure_without_draft(site, fake_net, setup, reason):
    [folder] = _prepared(site, fake_net)
    setup(folder)
    [line] = pr.finalize()
    assert "❌ 논문 실패 (1/3): https://arxiv.org/abs/2612.00001" in line and reason in line
    assert not list((site / "_drafts").glob("paper-*.md")) and not folder.exists()


def test_finalize_dry_run_keeps_folder(site, fake_net, monkeypatch, caplog):
    [folder] = _prepared(site, fake_net)
    (folder / "review.json").write_text(json.dumps(good_review(figures=[])), encoding="utf-8")
    monkeypatch.setattr(article_draft, "DRY_RUN", True)
    with caplog.at_level(logging.INFO):
        pr.finalize()
    assert "DRY_RUN: _drafts/paper-2612-00001.md" in caplog.text
    assert folder.exists() and not (site / "_drafts" / "paper-2612-00001.md").exists()


def test_finalize_no_known_tags_keeps_tags(site, fake_net, monkeypatch):
    monkeypatch.setattr(article_draft, "article_tags", lambda: [])
    [folder] = _prepared(site, fake_net)
    review = good_review(tags=["LLM"], figures=[{"n": 1, "caption": "a"}, {"n": 1, "caption": "b"},
                                               {"n": 2, "caption": "c"}])
    (folder / "review.json").write_text(json.dumps(review), encoding="utf-8")
    monkeypatch.setattr(pr, "MAX_FIGURES", 1)
    pr.finalize()
    text = (site / "_drafts" / "paper-2612-00001.md").read_text(encoding="utf-8")
    assert 'tags: ["paper-review", "LLM"]' in text and "Figure 1. a (출처" in text and "Figure 2" not in text


def test_validate_review():
    assert pr.validate_review(good_review()) == []
    assert pr.validate_review([]) == ["최상위가 객체가 아님"]
    errors = pr.validate_review({"title": " ", "description": "x" * 121, "tags": "LLM", "body": "### 배경\n",
                                 "figures": [{"n": 0, "caption": "c"}], "extra": 1})
    joined = " | ".join(errors)
    for part in ("모르는 항목: extra", "title가 비었거나", f"{pr.DESCRIPTION_MAX}자를 넘음", "tags가 문자열 배열",
                 "figures 항목", "헤딩이 정해진 순서"):
        assert part in joined
    assert pr.validate_review(good_review(figures=[{"n": True, "caption": "c"}]))
    assert pr.validate_review(good_review(body=7)) == ["body가 비었거나 문자열이 아님"]
    swapped = GOOD_BODY.replace("### 방법", "### X").replace("### 핵심 아이디어", "### 방법")
    assert pr.validate_review(good_review(body=swapped))


def test_main_cli(site, fake_net, monkeypatch, caplog):
    _inbox(site, ["2612.00001"])
    with caplog.at_level(logging.INFO):
        assert pr.main(["prepare"]) == 0
    assert "작성할 폴더:" in caplog.text and "2612.00001" in caplog.text and "작성할 논문 1편" in caplog.text
    _inbox(site, [])
    caplog.clear()
    with caplog.at_level(logging.INFO):
        assert pr.main(["prepare"]) == 0
    assert "작성할 논문 0편" in caplog.text  # 루틴은 이 줄을 보고 바로 끝낸다
    called: list[str] = []
    monkeypatch.setattr(pr, "finalize", lambda: called.append("f") or [])
    assert pr.main(["finalize"]) == 0 and called == ["f"]
    with pytest.raises(SystemExit):
        pr.main(["write"])


def test_work_root_is_ignored_by_git():
    gitignore = Path(__file__).resolve().parents[2] / ".gitignore"
    assert ".review_work/" in gitignore.read_text(encoding="utf-8").splitlines()


def test_prepare_stops_at_daily_room(site, fake_net):
    _inbox(site, ["2612.00001", "2612.00002", "2612.00004"])
    assert [f.name for f in pr.prepare()] == ["2612.00001", "2612.00002"]


def test_check_reports_problems(site, fake_net, caplog):
    assert pr.check() == 0  # 작업 폴더가 없으면 문제 없음
    folders = _prepared(site, fake_net, ("2612.00001", "2612.00002"))
    (folders[0] / "review.json").write_text(json.dumps(good_review()), encoding="utf-8")
    with caplog.at_level(logging.INFO):
        assert pr.main(["check"]) == 1
    assert "[2612.00001] 통과" in caplog.text and "[2612.00002] 문제: review.json이 없음" in caplog.text
    (folders[1] / "review.json").write_text("{", encoding="utf-8")
    assert pr.check() == 1
    (folders[1] / "review.json").unlink()
    (folders[1] / "skip.txt").write_text("못 읽음", encoding="utf-8")
    assert pr.main(["check"]) == 0


PAGES = "=== 1쪽 ===\nIntro\nMethod\n\n=== 2쪽 ===\nResults\nReferences\n[1] Foo. 2024.\n\n" \
    "=== 3쪽 ===\n[2] Bar. 2025.\n\n=== 4쪽 ===\nTitle again\nSupplementary Material\nA. Details\n"


def test_split_body_drops_references_and_keeps_appendix():
    body, appendix = pr.split_body(PAGES)
    assert body == "=== 1쪽 ===\nIntro\nMethod\n\n=== 2쪽 ===\nResults\n"
    assert appendix.startswith("=== 4쪽 ===\nTitle again") and "Bar" not in appendix


@pytest.mark.parametrize("text, expected", [
    ("=== 1쪽 ===\nIntro\n", ("=== 1쪽 ===\nIntro\n", "")),  # 참고문헌 줄이 없으면 전부 본문
    ("=== 1쪽 ===\nIntro\nBIBLIOGRAPHY\n[1] Foo\n", ("=== 1쪽 ===\nIntro\n", "")),  # 부록 없음
    ("=== 1쪽 ===\nIntro\nReferences\nAppendix\n", ("=== 1쪽 ===\nIntro\n", "")),  # 같은 쪽의 표시는 부록 아님
])
def test_split_body_edge_cases(text, expected):
    assert pr.split_body(text) == expected


def test_split_body_skips_stray_references_word_and_reference_titles():
    text = ("=== 1쪽 ===\nIntro\nReferences\nstale camera\n\n=== 2쪽 ===\nMore body\nReferences\n[1] Foo. 2024.\n\n"
            "=== 3쪽 ===\nA Survey on Procedural Modelling for\nCities. 2025.\n\n=== 4쪽 ===\nAppendix\nA. Extra\n")
    body, appendix = pr.split_body(text)
    assert body.endswith("=== 2쪽 ===\nMore body\n") and "stale camera" in body  # 표 안의 낱말 줄에서 자르지 않음
    assert appendix.startswith("=== 4쪽 ===\nAppendix")  # 참고문헌 제목 줄('A Survey ...')은 부록 표시가 아님
