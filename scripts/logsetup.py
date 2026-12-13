"""스크립트 공통 로그 설정: 예전 print 처럼 메시지만 표준 출력에 찍는다 (GitHub Actions 로그에서 그대로 보임)."""
import logging
import sys


def setup_logging(level: int = logging.INFO) -> None:
    """루트 로거를 '메시지만, stdout' 형식으로 맞춘다. 이미 설정돼 있으면 바꾸지 않는다."""
    logging.basicConfig(level=level, format="%(message)s", stream=sys.stdout)
