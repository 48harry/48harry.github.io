"""paper_review: Gemini 호출부(프롬프트·업로드)와 남은 갈래. 네트워크 없이 가짜 클라이언트로 확인한다."""
import logging
from types import SimpleNamespace

import pytest
from google.genai import types

import article_draft
import gemini_util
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


class FakeFiles:
    """Files API 가짜: upload 후 get 을 부를 때마다 states 의 다음 상태를 준다."""

    def __init__(self, states, delete_error=None):
        self.states = list(states)
        self.delete_error = delete_error
        self.deleted = []

    def _file(self):
        return SimpleNamespace(name="files/1", state=self.states.pop(0))

    def upload(self, file, config):
        return self._file()

    def get(self, name):
        return self._file()

    def delete(self, name):
        if self.delete_error:
            raise self.delete_error
        self.deleted.append(name)


@pytest.fixture
def no_wait(monkeypatch):
    monkeypatch.setattr(pr.time, "sleep", lambda s: None)


def test_write_review_inline_pdf(monkeypatch):
    seen = {}

    def fake_call(client, contents, config=None):
        seen["contents"] = contents
        return '{"title": "T"}'

    monkeypatch.setattr(gemini_util, "call_gemini", fake_call)
    meta = {"id": "1", "title": "T"}
    assert pr.write_review("c", b"%PDF-1", meta, [], []) == {"title": "T"}
    assert isinstance(seen["contents"][0], types.Part)


@pytest.mark.parametrize("delete_error", [None, RuntimeError("삭제 실패")])
def test_write_review_uploads_big_pdf_and_deletes_it(monkeypatch, no_wait, delete_error):
    monkeypatch.setattr(pr, "PDF_INLINE_MAX", 3)
    files = FakeFiles([types.FileState.PROCESSING, types.FileState.ACTIVE], delete_error)
    monkeypatch.setattr(gemini_util, "call_gemini", lambda client, contents, config=None: '{"ok": 1}')
    assert pr.write_review(SimpleNamespace(files=files), b"%PDF-1234", {"id": "1"}, [], []) == {"ok": 1}
    assert files.deleted == ([] if delete_error else ["files/1"])


def test_upload_pdf_fails_when_processing_does_not_finish(monkeypatch, no_wait):
    files = FakeFiles([types.FileState.FAILED])
    with pytest.raises(RuntimeError, match="Files API 처리 실패"):
        pr.upload_pdf(SimpleNamespace(files=files), b"x")


def test_fit_pdf_when_trimming_raises(monkeypatch):
    monkeypatch.setattr(pr, "PDF_FILE_MAX", 1)

    def boom(pdf):
        raise ValueError("깨진 PDF")

    monkeypatch.setattr(pr, "trim_appendix", boom)
    with pytest.raises(pr.PermanentFailure):
        pr.fit_pdf(b"xx")


def test_fetch_figure_dry_run_and_failure(site, monkeypatch, caplog):
    fig = {"n": 1, "src": "https://arxiv.org/html/2612.00001v1/a.png", "caption": "c"}
    monkeypatch.setattr(pr, "download", lambda url, n: b"data")
    monkeypatch.setattr(article_draft, "DRY_RUN", True)
    with caplog.at_level(logging.INFO):
        assert pr.fetch_figure("2612.00001", fig) == "/assets/img/papers/2612.00001/fig1.png"
    assert "그림 저장 생략" in caplog.text and not (site / "assets").exists()
    monkeypatch.setattr(article_draft, "DRY_RUN", False)
    assert pr.fetch_figure("2612.00001", fig) is None  # b"data" 는 그림이 아니라 저장 실패


def test_review_one_filters_tags_and_dry_run(site, monkeypatch, caplog):
    monkeypatch.setattr(article_draft, "DRY_RUN", True)
    monkeypatch.setattr(pr, "fetch_arxiv_meta", lambda id: {"id": id, "title": "", "authors": []})
    monkeypatch.setattr(pr, "fetch_figures", lambda id: [])
    monkeypatch.setattr(pr, "download", lambda url, n: b"%PDF-1.4")
    monkeypatch.setattr(pr, "write_review", lambda *a: {
        "title": "Draft Title", "description": "d", "tags": ["LLM", "없는태그"], "body": "x", "figures": None})
    with caplog.at_level(logging.INFO):
        path = pr.review_one("client", "2612.00001", ["LLM"])
    assert path.name == "draft-title.md" and not path.exists()
    assert 'tags: ["paper-review", "LLM"]' in caplog.text
