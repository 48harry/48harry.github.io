"""태그 표기 통일: 같은 뜻의 영어 태그를 블로그가 이미 쓰는 한국어 태그로 바꾼다.

봇(뉴스레터·아티클·논문 리뷰)이 Gemini가 붙인 태그를 그대로 쓰면 '보안'과 'Security',
'오픈소스'와 'Open Source'처럼 같은 주제가 태그 페이지에서 둘로 갈라진다.
모든 봇이 저장 직전에 normalize_tags 를 거치게 해서 한 이름으로 모은다.
"""
from collections.abc import Iterable

# 키는 소문자. 값은 태그 페이지에 보일 표기.
TAG_ALIASES: dict[str, str] = {
    "security": "보안",
    "cybersecurity": "보안",
    "open source": "오픈소스",
    "opensource": "오픈소스",
    "engineering culture": "개발 문화",
    "developer culture": "개발 문화",
    "data": "데이터",
    "data engineering": "데이터",
    "networking": "인프라",
    "infrastructure": "인프라",
    "infra": "인프라",
    "machine learning": "머신러닝",
    "performance": "성능",
    "hardware": "하드웨어",
    "web": "웹",
    "policy": "정책",
    "science": "과학",
    "spacex": "과학",
    "evaluation": "평가",
    "retrospective": "회고",
    "recommender system": "추천 시스템",
    "recommender systems": "추천 시스템",
    "recommendation": "추천 시스템",
    "agent": "에이전트",
    "agents": "에이전트",
    "ai agent": "에이전트",
    "ai agents": "에이전트",
    "devtools": "개발 도구",
    "developer tools": "개발 도구",
    "version control": "개발 도구",
    "retro": "레트로 컴퓨팅",
    "retrocomputing": "레트로 컴퓨팅",
    "retro computing": "레트로 컴퓨팅",
    "ai bubble": "AI",
    "openai": "AI",
    "deepseek": "AI",
}


def normalize_tag(tag: object) -> str:
    """공백을 정리하고, 별칭이면 대표 표기로 바꾼다. 별칭이 아니면 입력 표기를 그대로 둔다."""
    text = " ".join(str(tag).split())
    return TAG_ALIASES.get(text.lower(), text)


def normalize_tags(tags: Iterable[object]) -> list[str]:
    """태그 목록을 대표 표기로 바꾸고, 빈 값과 중복(대소문자 무시)을 순서를 지키며 뺀다."""
    result: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        name = normalize_tag(tag)
        if name and name.lower() not in seen:
            seen.add(name.lower())
            result.append(name)
    return result
