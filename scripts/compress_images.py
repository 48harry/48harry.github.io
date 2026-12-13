"""블로그 이미지 압축: 화질이 눈에 띄게 달라지지 않는 범위에서만 파일을 줄인다.

- PNG: 무손실 최적화와 256색 팔레트 변환을 둘 다 만들어 보고, 원본과의 차이(PSNR)가
  기준 이상인 것 중 가장 작은 것을 고른다. 색이 256개 이하인 스크린샷은 팔레트 변환도 무손실이다.
- JPEG: 품질 85로 다시 저장해 보고, 마찬가지로 PSNR 기준을 넘고 더 작을 때만 바꾼다.
- 가로가 max_width 보다 넓으면 비율을 지켜 줄인다(블로그 본문 폭보다 훨씬 넓은 그림은 낭비).
- GIF(움짤), WebP, SVG 는 건드리지 않는다.
- 줄어드는 양이 작으면(MIN_SAVING 미만) 원본을 그대로 둔다. 그래서 여러 번 돌려도 결과가 같다.

파일 이름은 바꾸지 않으므로 글 본문의 이미지 경로도 그대로다.

    python scripts/compress_images.py assets/img          # 폴더 전체
    python scripts/compress_images.py a.png b.jpg --min-kb 0
"""
import argparse
import io
import logging
import math
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

log = logging.getLogger(__name__)

MAX_WIDTH = 1600  # paper_review.MAX_WIDTH 와 같은 값
MIN_PSNR = 40.0  # dB. 이 이상이면 사람 눈으로 차이를 거의 못 느낀다
MIN_SAVING = 0.05  # 5% 미만으로 줄면 바꾸지 않음
JPEG_QUALITY = 85
SUFFIXES = {".png", ".jpg", ".jpeg"}


def psnr(a: Image.Image, b: Image.Image) -> float:
    """두 이미지(같은 크기)의 PSNR(dB). 완전히 같으면 무한대. 투명도도 비교한다."""
    mode = "RGBA" if "A" in a.getbands() or "A" in b.getbands() or "transparency" in a.info else "RGB"
    diff = ImageChops.difference(a.convert(mode), b.convert(mode))
    stat = ImageStat.Stat(diff)
    pixels = a.width * a.height * len(stat.sum2)
    mse = sum(stat.sum2) / pixels
    return math.inf if mse == 0 else 10 * math.log10(255**2 / mse)


def _encode(img: Image.Image, fmt: str, **kwargs: object) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt, **kwargs)
    return buf.getvalue()


def _png_candidates(img: Image.Image) -> list[bytes]:
    """무손실 최적화본과 256색 팔레트본"""
    lossless = _encode(img, "PNG", optimize=True)
    base = img if img.mode in ("RGB", "RGBA") else img.convert("RGBA" if "A" in img.getbands() or "transparency" in img.info else "RGB")
    method = Image.Quantize.FASTOCTREE if base.mode == "RGBA" else Image.Quantize.MEDIANCUT
    palette = _encode(base.quantize(colors=256, method=method), "PNG", optimize=True)
    return [lossless, palette]


def compress_bytes(data: bytes, suffix: str, max_width: int = MAX_WIDTH) -> bytes:
    """압축한 바이트를 돌려준다. 다루지 않는 형식이거나 충분히 줄지 않으면 data 를 그대로 돌려준다."""
    suffix = suffix.lower()
    if suffix not in SUFFIXES:
        return data
    with Image.open(io.BytesIO(data)) as opened:
        opened.load()
        if getattr(opened, "n_frames", 1) > 1:  # 움직이는 PNG(APNG)는 그대로
            return data
        img = opened.copy()
        img.info = dict(opened.info)
    resized = img.width > max_width
    if resized:
        img = img.resize((max_width, max(1, round(img.height * max_width / img.width))), Image.Resampling.LANCZOS)
    if suffix == ".png":
        candidates = _png_candidates(img)
    else:
        rgb = img.convert("RGB")
        candidates = [_encode(rgb, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)]
    best = data
    for out in candidates:
        with Image.open(io.BytesIO(out)) as got:
            got.load()
            if psnr(img, got) < MIN_PSNR:
                continue
        if len(out) < len(best):
            best = out
    if not resized and len(best) > len(data) * (1 - MIN_SAVING):
        return data
    return best


def compress_file(path: Path, min_bytes: int, max_width: int = MAX_WIDTH) -> tuple[int, int] | None:
    """파일을 제자리에서 줄인다. 바꿨으면 (전, 후) 크기, 아니면 None"""
    before = path.stat().st_size
    if path.suffix.lower() not in SUFFIXES or before < min_bytes:
        return None
    data = path.read_bytes()
    try:
        out = compress_bytes(data, path.suffix, max_width)
    except (OSError, ValueError) as e:  # 깨진 이미지는 건너뜀
        log.warning(f"건너뜀 {path}: {type(e).__name__}: {e}")
        return None
    if out is data:
        return None
    path.write_bytes(out)
    return before, len(out)


def iter_images(paths: Iterable[Path]) -> list[Path]:
    """파일은 그대로, 폴더는 안의 이미지 파일을 모두 (정렬해서)"""
    found: list[Path] = []
    for p in paths:
        if p.is_dir():
            found.extend(sorted(f for f in p.rglob("*") if f.is_file() and f.suffix.lower() in SUFFIXES))
        elif p.is_file():
            found.append(p)
    return found


def main(argv: Sequence[str] | None = None) -> int:
    """이미지들을 압축하고 줄어든 양을 로그로 남긴다. 항상 0 (압축 실패는 게시를 막지 않음)"""
    parser = argparse.ArgumentParser(description="블로그 이미지 압축")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--min-kb", type=int, default=100, help="이보다 작은 파일은 건너뜀 (기본 100KB)")
    parser.add_argument("--max-width", type=int, default=MAX_WIDTH)
    args = parser.parse_args(argv)
    total_before = total_after = 0
    for path in iter_images(args.paths):
        result = compress_file(path, args.min_kb * 1024, args.max_width)
        if result:
            before, after = result
            total_before += before
            total_after += after
            log.info(f"{path}: {before / 1024:.0f}KB → {after / 1024:.0f}KB")
    if total_before:
        log.info(f"합계 {total_before / 1024:.0f}KB → {total_after / 1024:.0f}KB ({1 - total_after / total_before:.0%} 감소)")
    else:
        log.info("줄일 이미지가 없습니다.")
    return 0


if __name__ == "__main__":
    from logsetup import setup_logging

    setup_logging()
    sys.exit(main())
