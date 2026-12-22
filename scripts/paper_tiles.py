"""논문리뷰 목록의 타일 그림: 논문 그림마다 작은 WebP를 원본 옆에 만든다 (fig2.png → fig2.png.webp).

- 목록(_includes/paper-tile.html)만 이 파일을 쓰고, 글 본문은 원본을 그대로 쓴다.
- 축소본이 없으면 목록도 원본을 쓰므로, 이 스크립트가 돌기 전에도 그림은 보인다.
- 이미 있는 축소본은 원본과 같은 그림이면 두고, 원본이 다른 그림으로 바뀌었으면 다시 만든다.
- SVG, GIF 는 건드리지 않는다. WebP 가 원본보다 크면 만들지 않는다.

    python scripts/paper_tiles.py            # assets/img/papers 전체
"""
import argparse
import io
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from PIL import Image

from compress_images import iter_images, psnr

log = logging.getLogger(__name__)

PAPERS_DIR = Path("assets/img/papers")
TILE_WIDTH = 1200  # 가장 큰 타일(1920 화면의 최신 논문)이 1100px 남짓
QUALITY = 82
SAME_PSNR = 22.0  # dB. 축소본과 원본이 같은 그림이면 이보다 훨씬 높고, 다른 그림이면 낮다


def tile_path(src: Path) -> Path:
    """원본 그림의 축소본 경로"""
    return src.with_name(src.name + ".webp")


def _load(path: Path) -> Image.Image:
    """그림을 RGB(투명도가 있으면 RGBA)로 읽는다"""
    with Image.open(path) as opened:
        opened.load()
        has_alpha = "A" in opened.getbands() or "transparency" in opened.info
        return opened.convert("RGBA" if has_alpha else "RGB")


def tile_size(size: tuple[int, int]) -> tuple[int, int]:
    """비율을 지켜 TILE_WIDTH 안으로 줄인 크기"""
    width, height = size
    if width <= TILE_WIDTH:
        return size
    return TILE_WIDTH, max(1, round(height * TILE_WIDTH / width))


def is_current(img: Image.Image, tile: Path) -> bool:
    """축소본이 지금 원본(타일 크기로 줄인 img)과 같은 그림인지"""
    if not tile.is_file():
        return False
    try:
        got = _load(tile)
    except (OSError, ValueError):  # 깨진 축소본은 다시 만든다
        return False
    return got.size == img.size and psnr(img, got) >= SAME_PSNR


def make_tile(src: Path) -> int | None:
    """축소본을 만들고 그 크기(바이트)를 돌려준다. 만들 필요가 없으면 None"""
    img = _load(src)
    size = tile_size(img.size)
    if size != img.size:
        img = img.resize(size, Image.Resampling.LANCZOS)
    tile = tile_path(src)
    if is_current(img, tile):
        return None
    buf = io.BytesIO()
    img.save(buf, "WEBP", quality=QUALITY, method=6)
    data = buf.getvalue()
    if len(data) >= src.stat().st_size:
        tile.unlink(missing_ok=True)  # 예전 그림의 축소본이 남아 있으면 목록에 틀린 그림이 나온다
        return None
    tile.write_bytes(data)
    return len(data)


def main(argv: Sequence[str] | None = None) -> int:
    """축소본을 만들고 결과를 로그로 남긴다. 항상 0 (실패한 그림은 목록이 원본을 쓴다)"""
    parser = argparse.ArgumentParser(description="논문리뷰 타일 그림 만들기")
    parser.add_argument("dir", nargs="?", type=Path, default=PAPERS_DIR)
    args = parser.parse_args(argv)
    made = 0
    for src in iter_images([args.dir]):
        try:
            size = make_tile(src)
        except (OSError, ValueError) as e:  # 깨진 이미지는 건너뜀
            log.warning(f"건너뜀 {src}: {type(e).__name__}: {e}")
            continue
        if size:
            made += 1
            log.info(f"{src}: {src.stat().st_size / 1024:.0f}KB → {size / 1024:.0f}KB")
    log.info(f"타일 그림 {made}개를 만들었습니다.")
    return 0


if __name__ == "__main__":
    from logsetup import setup_logging

    setup_logging()
    sys.exit(main())
