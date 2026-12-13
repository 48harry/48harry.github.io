import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture
def site(tmp_path, monkeypatch):
    """article_draft 의 경로들을 임시 폴더로 돌리고, 시각을 고정하고, Gemini 클라이언트를 가짜로 바꾼다"""
    import article_draft
    import gemini_util

    drafts, posts = tmp_path / "_drafts", tmp_path / "_posts"
    (drafts / "papers").mkdir(parents=True)
    posts.mkdir()
    monkeypatch.setattr(article_draft, "ROOT", tmp_path)
    monkeypatch.setattr(article_draft, "DRAFTS", drafts)
    monkeypatch.setattr(article_draft, "POSTS", posts)
    monkeypatch.setattr(article_draft, "INBOX", drafts / "_inbox.md")
    monkeypatch.setattr(article_draft, "CLIPS", drafts / "_clips")
    monkeypatch.setattr(article_draft, "STATUS", drafts / "_status.md")
    monkeypatch.setattr(article_draft, "DRY_RUN", False)
    monkeypatch.setattr(article_draft, "now_kst", datetime(2026, 12, 7, 9, 0, tzinfo=article_draft.KST))
    monkeypatch.setattr(gemini_util, "make_client", lambda **kw: "client")
    return tmp_path
