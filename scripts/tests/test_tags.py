"""tags: 영어 별칭 태그를 기존 한국어 태그로 모으는지."""
from tags import TAG_ALIASES, normalize_tag, normalize_tags


def test_normalize_tag_maps_alias_case_insensitively():
    assert normalize_tag("Cybersecurity") == "보안"
    assert normalize_tag("  open   SOURCE ") == "오픈소스"


def test_normalize_tag_keeps_unknown_tag_as_written():
    assert normalize_tag(" Hacker  News ") == "Hacker News"
    assert normalize_tag(42) == "42"


def test_normalize_tags_dedupes_after_mapping_and_drops_empty():
    assert normalize_tags(["AI", "OpenAI", "Security", "보안", "", "ai", "LLM"]) == ["AI", "보안", "LLM"]


def test_aliases_are_lowercase_keys():
    assert all(k == k.lower() and v for k, v in TAG_ALIASES.items())
