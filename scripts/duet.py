"""Duet 예약 실행의 단일 진입점

    python scripts/duet.py prepare  [--only newsletter|article|candidates|paper]
    python scripts/duet.py check
    python scripts/duet.py finalize

prepare 는 작업마다 할 일을 찾아 작업 폴더를 만들고 `작성할 폴더: <경로>` 줄과 맨 끝에 `작성할 작업 N개` 를 찍는다.
0개면 Duet 은 그 자리에서 끝낸다. 한 작업이 예외를 내도 나머지 작업은 계속한다.
논문 리뷰(paper)는 사용자가 요청할 때만 쓴다(2026-12-20). 그래서 prepare 는 --only paper 일 때만 논문을 준비하고,
finalize 는 남아 있는 작업 폴더를 모두 마무리한다. 논문 리뷰는 scripts/paper_review.py 의 prepare/check/finalize 를
그대로 부른다(작업 폴더 .review_work/).
실행 절차는 docs/duet-runs.md 참고.
"""
import argparse
import logging
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import article_draft
import daily_newsletter
import duet_work
import paper_candidates
import paper_review

log = logging.getLogger(__name__)

# 작업 이름 → (prepare, finalize). 순서대로 돈다
JOBS: dict[str, tuple[Callable[[], list[Path]], Callable[[], Any]]] = {
    "newsletter": (daily_newsletter.prepare, daily_newsletter.finalize),
    "article": (article_draft.prepare, article_draft.finalize),
    "candidates": (paper_candidates.prepare, paper_candidates.finalize),
    "paper": (paper_review.prepare, paper_review.finalize),
}


# 예약 실행에서 돌지 않고 --only 로 부를 때만 준비하는 작업
ON_REQUEST = {"paper"}


def _selected(only: str | None, scheduled: bool) -> list[str]:
    if only:
        return [only]
    return [n for n in JOBS if not (scheduled and n in ON_REQUEST)]


def prepare(only: str | None = None) -> list[Path]:
    """작업마다(--only 가 없으면 ON_REQUEST 제외) prepare 를 부르고 만든 폴더를 모두 돌려준다. 예외를 낸 작업은 로그만 남기고 건너뛴다"""
    folders: list[Path] = []
    for name in _selected(only, scheduled=True):
        log.info(f"== {name} ==")
        try:
            folders += JOBS[name][0]()
        except Exception as e:
            log.warning(f"[{name}] prepare 실패: {type(e).__name__}: {e}")
    return folders


def check() -> int:
    """result.json(논문은 review.json)을 미리 검사한다. 문제 있는 폴더 수"""
    bad = 0
    for job in duet_work.jobs():
        for folder in duet_work.folders(job):
            problems = duet_work.check_folder(folder)
            if problems:
                bad += 1
                log.warning(f"[{job}/{folder.name}] 문제: " + "; ".join(problems))
            else:
                log.info(f"[{job}/{folder.name}] 통과")
    return bad + paper_review.check()


def finalize(only: str | None = None) -> None:
    """작업마다 finalize 를 부른다(작업 폴더가 없으면 그 작업은 할 일 없음). 예외를 낸 작업은 로그만 남기고 다음으로"""
    for name in _selected(only, scheduled=False):
        try:
            JOBS[name][1]()
        except Exception as e:
            log.warning(f"[{name}] finalize 실패: {type(e).__name__}: {e}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Duet 예약 실행: 준비, 검사, 마무리 (작성은 Duet)")
    parser.add_argument("step", choices=["prepare", "check", "finalize"])
    parser.add_argument("--only", choices=list(JOBS))
    args = parser.parse_args(argv)
    if args.step == "prepare":
        folders = prepare(args.only)
        for folder in folders:
            log.info(f"작성할 폴더: {folder.as_posix()}")
        log.info(f"작성할 작업 {len(folders)}개")  # Duet 은 이 줄이 0개면 바로 끝낸다
    elif args.step == "check":
        return 1 if check() else 0
    else:
        finalize(args.only)
    return 0


if __name__ == "__main__":
    from logsetup import setup_logging

    setup_logging()
    sys.exit(main())
