import io

import pytest
import yaml
from PIL import Image

import article_draft
import paper_review as pr
from article_draft import split_front
from paper_review import (checked_ids, pending_ids, place_figures, render_review,
                          reviewed_ids, sanitize_liquid, save_figure)


def test_checked_ids():
    assert checked_ids("- [x] ▲9 [A](https://arxiv.org/abs/2612.00001)\n- [ ] ▲8 [B](https://arxiv.org/abs/2612.00002)\n- [X] ▲7 [C](https://arxiv.org/abs/2612.00003v2)") == ["2612.00001", "2612.00003"]


def test_reviewed_ids_only_counts_reviews():
    news = "---\ntags: [Hacker News]\n---\n[x](https://arxiv.org/abs/2611.27425)"
    review = "---\ntags: [\"paper-review\"]\n---\n논문 : [arXiv 2407.04620](https://arxiv.org/abs/2407.04620) · A"
    assert reviewed_ids([news, review], []) == {"2407.04620"}


def test_reviewed_ids_gives_up_after_failures():
    line = "- 2026-12-05 10:00 ❌ 논문 실패 (1/3): https://arxiv.org/abs/2612.00009 — x"
    assert "2612.00009" not in reviewed_ids([], [line] * 2) and "2612.00009" in reviewed_ids([], [line] * 3)


def test_reviewed_ids_counts_done_status():
    line = "- 2026-12-05 10:00 📄 논문 초안: [[t]] ← https://arxiv.org/abs/2612.00008"
    assert reviewed_ids([], [line]) == {"2612.00008"}


def test_pending_ids_dedupes():
    assert pending_ids(["- [x] [A](https://arxiv.org/abs/2612.00001)"], "https://arxiv.org/abs/2612.00001v2\nhttps://arxiv.org/abs/2407.04620", {"2407.04620"}) == ["2612.00001"]


def test_sanitize_liquid():
    assert "{{" not in sanitize_liquid(r"$$\frac{{a}}{b}$$ {%x%}") and "{%" not in sanitize_liquid("{%x%}")
    assert "}}" not in sanitize_liquid("a}}}b") and "{{" not in sanitize_liquid("a{{{b")


def test_place_figures():
    out = place_figures("A\n\n{{FIG:1}}\n\nB", {1: {"caption": "구조", "path": "/assets/img/papers/2612.00001/fig1.png"}})
    assert "![Figure 1](/assets/img/papers/2612.00001/fig1.png)\n*Figure 1. 구조 (출처: 논문)*" in out


def test_place_figures_tolerates_spacing():
    out = place_figures("A\n\n{{ FIG: 3 }}\n\nB", {3: {"caption": "c", "path": "/x/fig3.png"}})
    assert "![Figure 3](/x/fig3.png)" in out and "FIG" not in out


def test_place_figures_drops_unknown():
    out = place_figures("A\n\n{{FIG:7}}\n\nB", {})
    assert "{{FIG" not in out and out == "A\n\nB"


def test_place_figures_missing_image_leaves_comment():
    assert "<!-- 🖼 Figure 2: 결과 — 직접 붙여넣기 -->" in place_figures("{{FIG:2}}", {2: {"caption": "결과", "path": None}})


def test_render_review_front_matter():
    text = render_review({"id": "2407.04620", "authors": ["A", "B", "C", "D"], "comment": "Accepted at ICML 2025"}, {"title": "T: \"x\"", "description": "설명", "tags": ["LLM", "article"]}, "### 배경\n\n본문")
    front = yaml.safe_load(split_front(text)[0])
    assert front["tags"][0] == "paper-review" and "article" not in front["tags"] and front["mathjax"] is True and front["published"] is False
    assert "논문 : [arXiv 2407.04620](https://arxiv.org/abs/2407.04620) · A, B, C et al. · ICML 2025" in text


def test_render_review_maps_english_tags():
    text = render_review({"id": "2407.04620", "authors": ["A"], "comment": None},
                         {"title": "T", "description": "d", "tags": ["Agents", "에이전트", "Evaluation"]}, "본문")
    assert yaml.safe_load(split_front(text)[0])["tags"] == ["paper-review", "에이전트", "평가"]


def test_render_review_layout():
    text = render_review({"id": "2407.04620", "authors": ["A"], "comment": None},
                         {"title": "T", "description": "d", "tags": ["paper-review", "LLM", "a", "b", "c"]},
                         "### 배경\n\n$$\\frac{{a}}{b}$$\n\n### 마치면서\n\n<!-- ✏️ 내 생각 -->")
    front_raw, body = split_front(text)
    keys = [l.split(":")[0] for l in front_raw.splitlines()]
    assert keys == ["layout", "title", "subtitle", "description", "tags", "date", "mathjax", "author", "published"]
    assert yaml.safe_load(front_raw)["tags"] == ["paper-review", "LLM", "a", "b"]
    assert "논문 : [arXiv 2407.04620](https://arxiv.org/abs/2407.04620) · A\n" in body
    assert "{{" not in body
    assert text.endswith("\n<!-- ✏️ 마치면서에 내 생각을 쓰고, 다 고쳤으면 위의 published를 true로 -->\n")


def _png(width, height):
    buf = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(buf, format="PNG")
    return buf.getvalue()


def test_save_figure_shrinks_wide_images(tmp_path):
    dest = tmp_path / "a" / "fig1.png"
    save_figure(_png(3200, 800), dest)
    with Image.open(dest) as img:
        assert img.size == (1600, 400)


def test_save_figure_keeps_small_images(tmp_path):
    data = _png(800, 600)
    save_figure(data, tmp_path / "fig1.png")
    out = (tmp_path / "fig1.png").read_bytes()
    assert len(out) <= len(data)
    with Image.open(io.BytesIO(out)) as img:
        assert img.size == (800, 600)


def test_save_figure_keeps_gif_as_is(tmp_path):
    buf = io.BytesIO()
    Image.new("P", (40, 30)).save(buf, format="GIF")
    save_figure(buf.getvalue(), tmp_path / "fig2.gif")
    assert (tmp_path / "fig2.gif").read_bytes() == buf.getvalue()


def test_save_figure_svg_as_is(tmp_path):
    svg = b'<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10"/></svg>'
    save_figure(svg, tmp_path / "fig3.svg")
    assert (tmp_path / "fig3.svg").read_bytes() == svg


def test_save_figure_rejects_scripted_svg(tmp_path):
    with pytest.raises(ValueError):
        save_figure(b'<svg onload="alert(1)"></svg>', tmp_path / "fig3.svg")
    assert not (tmp_path / "fig3.svg").exists()


@pytest.mark.parametrize("svg", [
    b'<svg><foreignObject><div/></foreignObject></svg>',
    b'<svg><a href="javascript&#58;alert(1)"/></svg>',
    b'<svg><image href="data:image/png;base64,AA"/></svg>',
    b"<svg><image href='data:text/html,x'/></svg>",
])
def test_save_figure_rejects_more_svg_tricks(tmp_path, svg):
    with pytest.raises(ValueError):
        save_figure(svg, tmp_path / "fig3.svg")


def test_figure_target_only_arxiv_hosts():
    assert pr.figure_target("2407.04620", {"n": 2, "src": "https://arxiv.org/html/2407.04620v1/x2.png"}) == (
        "https://arxiv.org/html/2407.04620v1/x2.png", "assets/img/papers/2407.04620/fig2.png")
    assert pr.figure_target("2407.04620", {"n": 3, "src": "https://arxiv.org/html/2407.04620v1/x3.svg"})[1].endswith("fig3.svg")
    assert pr.figure_target("2407.04620", {"n": 1, "src": "https://evilarxiv.org/x.png"}) is None
    assert pr.figure_target("2407.04620", {"n": 1, "src": "data:image/png;base64,xx"}) is None
    assert pr.figure_target("2407.04620", {"n": 1, "src": "https://arxiv.org/html/x/fig.bmp"}) is None
    assert pr.figure_target("2407.04620", None) is None


def test_publish_converts_obsidian_math_only_for_mathjax_posts(site):
    drafts = site / "_drafts"
    body = "\n가중치 $W_t$를 쓴다.\n$$ x = 1 $$\n값은 $5 정도\n"
    (drafts / "paper.md").write_text("---\ntitle: P\ntags:\n  - paper-review\ndate: 2026-12-01 10:00:00 +0900\nmathjax: true\npublished: true\n---\n" + body, encoding="utf-8")
    (drafts / "plain.md").write_text("---\ntitle: A\nmathjax: false\npublished: true\n---\n" + body, encoding="utf-8")
    article_draft.publish_drafts()
    paper = (site / "_posts" / "2026-12-07-paper.md").read_text(encoding="utf-8")
    plain = (site / "_posts" / "2026-12-07-plain.md").read_text(encoding="utf-8")
    assert "가중치 $$W_t$$를 쓴다.\n\n$$ x = 1 $$\n\n값은 $5 정도" in paper
    assert paper.count("date:") == 1 and "date: 2026-12-07 09:00:00 +0900" in paper
    assert body in plain


def make_pdf(texts):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    w = PdfWriter()
    font = w._add_object(DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                           NameObject("/Subtype"): NameObject("/Type1"),
                                           NameObject("/BaseFont"): NameObject("/Helvetica")}))
    for t in texts:
        page = w.add_blank_page(612, 792)
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 72 700 Td ({t}) Tj ET".encode())
        page[NameObject("/Contents")] = w._add_object(stream)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()
