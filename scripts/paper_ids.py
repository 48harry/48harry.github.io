"""arXiv id 유틸: URL에서 신식 id를 버전 없이 뽑는다."""
import re

_PAT = re.compile(
    r"^https?://(?:www\.)?(?:arxiv\.org/(?:abs|pdf|html)|huggingface\.co/papers)/"
    r"(\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?/?(?:[?#].*)?$",
    re.IGNORECASE,
)


def arxiv_id(url: str):
    m = _PAT.match((url or "").strip())
    return m.group(1) if m else None


def is_paper_url(url: str) -> bool:
    return arxiv_id(url) is not None


def abs_url(id: str) -> str:
    return f"https://arxiv.org/abs/{id}"
