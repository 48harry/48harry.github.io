"""_drafts/_status.md merge=union: Actions 와 Duet 이 같은 파일 앞쪽에 줄을 붙여도 rebase 가 멈추지 않는지 임시 저장소로 본다"""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HEADER = "# 기록\n\n설명\n\n"

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git 없음")


def _git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True,
                          capture_output=True, text=True).stdout


def _write(repo, lines):
    (repo / "_drafts" / "_status.md").write_text(HEADER + "\n".join(lines) + "\n", encoding="utf-8")


def test_gitattributes_has_union_line():
    assert "_drafts/_status.md merge=union" in (ROOT / ".gitattributes").read_text(encoding="utf-8")


def test_rebase_keeps_both_sides(tmp_path):
    origin, work = tmp_path / "origin", tmp_path / "work"
    origin.mkdir()
    _git(origin, "init", "-q", "-b", "main")
    (origin / "_drafts").mkdir()
    shutil.copy(ROOT / ".gitattributes", origin / ".gitattributes")
    base = ["- 2026-12-18 10:00 📤 게시: a", "- 2026-12-17 10:00 📤 게시: b"]
    _write(origin, base)
    _git(origin, "add", ".")
    _git(origin, "commit", "-q", "-m", "base")
    _git(tmp_path, "clone", "-q", str(origin), str(work))

    _write(origin, ["- 2026-12-20 10:00 📤 게시: actions"] + base)  # Actions 가 먼저 올림
    _git(origin, "commit", "-q", "-am", "actions")
    _write(work, ["- 2026-12-20 08:30 📄 논문 초안: duet"] + base)  # Duet 은 예전 main 위에서 씀
    _git(work, "commit", "-q", "-am", "duet")

    _git(work, "pull", "-q", "--rebase", "origin", "main")  # 충돌이면 CalledProcessError
    text = (work / "_drafts" / "_status.md").read_text(encoding="utf-8")
    assert text.startswith(HEADER) and text.count("# 기록") == 1
    assert "actions" in text and "duet" in text and all(l in text for l in base)
