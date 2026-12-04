"""외부 소스 파서: Hugging Face Daily Papers, arXiv API, arXiv HTML 그림."""
import re
import time
import xml.etree.ElementTree as ET
from urllib.parse import urljoin

import requests
from lxml import html as lxml_html

HEADERS = {"User-Agent": "48harry-blog-bot"}
TIMEOUT = 30
_ATOM = {"a": "http://www.w3.org/2005/Atom"}
_ARXIV_NS = "{http://arxiv.org/schemas/atom}"

_VENUES = ["NeurIPS", "ICML", "ICLR", "CVPR", "ICCV", "ECCV", "ACL", "EMNLP",
           "NAACL", "AAAI", "IJCAI", "KDD", "SIGMOD", "VLDB", "COLM", "CoRL",
           "RSS", "ICRA"]
_VENUE_RE = re.compile(
    r"\b(" + "|".join(_VENUES) + r")\b(?:[\s'\-]*((?:19|20)\d{2})\b)?"
)


def _strip_version(id: str) -> str:
    return re.sub(r"v\d+$", "", id.strip())


def parse_hf_day(data: list) -> list:
    items = []
    for e in data:
        p = e.get("paper") or {}
        items.append({
            "id": _strip_version(p.get("id", "")),
            "title": (p.get("title") or e.get("title") or "").strip(),
            "summary": (p.get("summary") or e.get("summary") or "").strip(),
            "upvotes": int(p.get("upvotes") or 0),
            "github": p.get("githubRepo") or None,
            "day": (p.get("submittedOnDailyAt") or "")[:10],
        })
    return items


def fetch_hf_day(day) -> list:
    r = requests.get(
        "https://huggingface.co/api/daily_papers",
        params={"date": day.strftime("%Y-%m-%d"), "limit": 100},
        headers=HEADERS, timeout=TIMEOUT,
    )
    r.raise_for_status()
    return parse_hf_day(r.json() or [])


def parse_arxiv_meta(xml: str) -> dict:
    root = ET.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    e = root.find("a:entry", _ATOM)
    if e is None:
        raise ValueError("no entry in arXiv response")
    comment = e.find(_ARXIV_NS + "comment")
    return {
        "id": _strip_version(e.findtext("a:id", default="", namespaces=_ATOM).rsplit("/abs/", 1)[-1]),
        "title": " ".join(e.findtext("a:title", default="", namespaces=_ATOM).split()),
        "authors": [" ".join(n.text.split()) for n in e.findall("a:author/a:name", _ATOM) if n.text],
        "published": e.findtext("a:published", default="", namespaces=_ATOM)[:10],
        "comment": " ".join(comment.text.split()) if comment is not None and comment.text else None,
    }


def fetch_arxiv_meta(id: str) -> dict:
    time.sleep(3)  # arXiv API etiquette
    r = requests.get("https://export.arxiv.org/api/query",
                     params={"id_list": id}, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    return parse_arxiv_meta(r.text)


def venue_from_comment(comment):
    if not comment:
        return None
    m = _VENUE_RE.search(comment)
    if not m:
        return None
    return f"{m.group(1)} {m.group(2)}" if m.group(2) else m.group(1)


def parse_figures(html: str, page_url: str) -> list:
    doc = lxml_html.fromstring(html)
    figs = []
    cls = 'contains(concat(" ", normalize-space(@class), " "), " ltx_figure ")'
    # outermost figures only: nested subfigure panels belong to their parent
    for fig in doc.xpath(f"//figure[{cls}][not(ancestor::figure[{cls}])]"):
        # the outer caption is the direct child; panel captions ("(a) ...") are nested
        caps = fig.xpath("./figcaption") + fig.xpath(".//figcaption")
        srcs = fig.xpath(".//img/@src | .//object/@data")  # <img>, or <object> for SVG
        if not srcs:
            continue
        for cap_el in caps:
            for math in cap_el.xpath(".//math"):  # keep alttext only; MathML doubles text
                for child in list(math):
                    math.remove(child)
                math.text = math.get("alttext") or ""
            cap = " ".join(cap_el.text_content().split())
            m = re.match(r"Figure\s+(\d+)\s*[:.]?\s*(.*)$", cap, re.S)
            if m:
                figs.append({
                    "n": int(m.group(1)),
                    "src": urljoin(page_url, srcs[0]),
                    "caption": m.group(2).strip(),
                })
                break
    return figs


def fetch_figures(id: str) -> list:
    url = f"https://arxiv.org/html/{id}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        # Resolve relative srcs against the requested URL, not a redirected
        # versioned one (srcs are written as "<id>v1/fig.png").
        return parse_figures(r.text, url)
    except Exception:
        return []


def download(url: str, max_bytes: int) -> bytes:
    r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    if len(r.content) > max_bytes:
        raise ValueError("too large")
    return r.content
