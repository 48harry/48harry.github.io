"""duet.py: 작업 묶음 실행. 작업 하나가 예외를 내도 나머지가 도는지, 마지막 줄 형식"""
import logging

import duet
import duet_work
import paper_review


def _jobs(monkeypatch, **jobs):
    monkeypatch.setattr(duet, "JOBS", jobs)


def test_prepare_continues_after_failure(site, monkeypatch, caplog):
    def boom():
        raise RuntimeError("네트워크")

    _jobs(monkeypatch, a=(boom, lambda: None), b=(lambda: [site / "x"], lambda: None))
    with caplog.at_level(logging.INFO):
        assert duet.prepare() == [site / "x"]
    assert "[a] prepare 실패: RuntimeError: 네트워크" in caplog.text


def test_prepare_only(site, monkeypatch):
    _jobs(monkeypatch, a=(lambda: [site / "a"], None), b=(lambda: [site / "b"], None))
    assert duet.prepare("b") == [site / "b"]


def test_main_prepare_prints_count(site, monkeypatch, caplog):
    _jobs(monkeypatch, a=(lambda: [site / "a"], None))
    with caplog.at_level(logging.INFO):
        assert duet.main(["prepare"]) == 0
    lines = caplog.text.strip().splitlines()
    assert any(f"작성할 폴더: {(site / 'a').as_posix()}" in l for l in lines)
    assert lines[-1].endswith("작성할 작업 1개")


def test_main_prepare_zero(site, monkeypatch, caplog):
    _jobs(monkeypatch, a=(lambda: [], None))
    with caplog.at_level(logging.INFO):
        duet.main(["prepare"])
    assert caplog.text.strip().splitlines()[-1].endswith("작성할 작업 0개")


def test_finalize_continues_after_failure(site, monkeypatch, caplog):
    done = []

    def boom():
        raise ValueError("x")

    _jobs(monkeypatch, a=(None, boom), b=(None, lambda: done.append("b")))
    with caplog.at_level(logging.INFO):
        assert duet.main(["finalize"]) == 0
    assert done == ["b"] and "[a] finalize 실패" in caplog.text


def test_finalize_only(site, monkeypatch):
    done = []
    _jobs(monkeypatch, a=(None, lambda: done.append("a")), b=(None, lambda: done.append("b")))
    duet.finalize("a")
    assert done == ["a"]


def test_check_counts_duet_and_paper_folders(site, monkeypatch, caplog):
    monkeypatch.setattr(paper_review, "check", lambda: 1)
    good, bad = duet_work.new_folder("j", "good"), duet_work.new_folder("j", "bad")
    for f in (good, bad):
        duet_work.write_task(f, {}, "p", {"type": "array"})
    (good / "result.json").write_text("[]", encoding="utf-8")
    with caplog.at_level(logging.INFO):
        assert duet.main(["check"]) == 1
    assert duet.check() == 2
    assert "[j/good] 통과" in caplog.text and "[j/bad] 문제: result.json이 없음" in caplog.text


def test_check_clean(site, monkeypatch):
    monkeypatch.setattr(paper_review, "check", lambda: 0)
    assert duet.main(["check"]) == 0


def test_real_jobs_registered():
    assert list(duet.JOBS) == ["newsletter", "article", "candidates", "paper"]


def test_paper_only_on_request(site, monkeypatch):
    calls = []
    _jobs(monkeypatch, a=(lambda: calls.append("a") or [], lambda: calls.append("fa")),
          paper=(lambda: calls.append("paper") or [], lambda: calls.append("fpaper")))
    duet.prepare()
    duet.prepare("paper")
    duet.finalize()  # 마무리는 남은 작업 폴더를 모두(--only paper 로 준비했어도 빠지지 않게)
    assert calls == ["a", "paper", "fa", "fpaper"]
