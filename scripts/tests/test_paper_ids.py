import importlib

from paper_ids import arxiv_id


def test_arxiv_id_variants():
    assert arxiv_id("https://arxiv.org/abs/2407.04620") == "2407.04620"
    assert arxiv_id("https://arxiv.org/pdf/2407.04620v2.pdf") == "2407.04620"
    assert arxiv_id("http://www.arxiv.org/html/2612.04123v1") == "2612.04123"
    assert arxiv_id("https://huggingface.co/papers/2612.04123") == "2612.04123"


def test_arxiv_id_strips_version():
    assert arxiv_id("https://arxiv.org/abs/2407.04620v3") == arxiv_id("https://arxiv.org/abs/2407.04620")


def test_non_paper_urls():
    assert arxiv_id("https://simonwillison.net/2024/Dec/31/llms-in-2024/") is None
    assert arxiv_id("https://arxiv.org/abs/cs/0701001") is None
    assert arxiv_id("https://arxiv.org/list/cs.LG/recent") is None


def test_article_inbox_skips_papers(tmp_path, monkeypatch):
    (tmp_path / "_drafts").mkdir()
    (tmp_path / "_posts").mkdir()
    (tmp_path / "_drafts" / "_inbox.md").write_text(
        "https://arxiv.org/abs/2407.04620\n", encoding="utf-8")
    monkeypatch.setenv("ARTICLE_ROOT", str(tmp_path))
    import article_draft
    importlib.reload(article_draft)

    def boom(url):
        raise AssertionError("논문 링크는 가져오지 않음")

    monkeypatch.setattr(article_draft, "fetch_article", boom)
    assert article_draft.prepare() == []
