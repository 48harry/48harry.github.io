"""compress_images: 화질 기준을 지키며 줄이는지, 다루지 않는 파일은 그대로 두는지."""
import io
import logging
import math
import random

import pytest
from PIL import Image

import compress_images as ci


def _encode(img: Image.Image, fmt: str = "PNG", **kw: object) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt, **kw)
    return buf.getvalue()


def _flat_png(width: int = 300, height: int = 200, mode: str = "RGB") -> bytes:
    """색이 몇 개뿐인 그림(스크린샷·도표 같은 것): 팔레트로 바꿔도 무손실"""
    img = Image.new(mode, (width, height), "white")
    for x in range(0, width, 10):
        img.paste((x % 255, 40, 200) + ((255,) if mode == "RGBA" else ()), (x, 0, x + 5, height))
    return _encode(img, compress_level=0)


def _noise(width: int = 120, height: int = 80) -> Image.Image:
    """무작위 잡음: 256색으로 줄이면 화질 기준을 못 넘는다"""
    rnd = random.Random(0)
    return Image.frombytes("RGB", (width, height), bytes(rnd.randrange(256) for _ in range(width * height * 3)))


def test_psnr_identical_is_infinite_and_noise_is_finite():
    img = _noise()
    assert ci.psnr(img, img) == math.inf
    other = Image.new("RGB", img.size, "black")
    assert 0 < ci.psnr(img, other) < 20


def test_psnr_compares_alpha():
    a = Image.new("RGBA", (4, 4), (0, 0, 0, 255))
    b = Image.new("RGBA", (4, 4), (0, 0, 0, 0))
    assert ci.psnr(a, b) < 10


def test_flat_png_becomes_lossless_palette():
    data = _flat_png()
    out = ci.compress_bytes(data, ".PNG")
    assert len(out) < len(data) * 0.5
    with Image.open(io.BytesIO(out)) as got, Image.open(io.BytesIO(data)) as src:
        assert got.size == src.size and ci.psnr(src, got) == math.inf


def test_rgba_and_grayscale_png():
    rgba = _flat_png(mode="RGBA")
    assert len(ci.compress_bytes(rgba, ".png")) < len(rgba)
    gray = _encode(Image.linear_gradient("L").resize((300, 300)), compress_level=0)
    out = ci.compress_bytes(gray, ".png")
    with Image.open(io.BytesIO(out)) as got, Image.open(io.BytesIO(gray)) as src:
        assert len(out) < len(gray) and ci.psnr(src, got) >= ci.MIN_PSNR


def test_noisy_png_rejects_palette_and_keeps_original_when_no_gain():
    data = _encode(_noise(), optimize=True)
    assert ci.compress_bytes(data, ".png") is data


def test_wide_png_is_resized_even_without_saving():
    data = _encode(_noise(400, 40), optimize=True)
    out = ci.compress_bytes(data, ".png", max_width=200)
    with Image.open(io.BytesIO(out)) as got:
        assert got.size == (200, 20)


def test_jpeg_reencoded_when_smaller_and_good():
    smooth = Image.linear_gradient("L").convert("RGB").resize((400, 300))
    data = _encode(smooth, "JPEG", quality=100)
    out = ci.compress_bytes(data, ".jpg")
    assert len(out) < len(data)
    with Image.open(io.BytesIO(out)) as got:
        assert got.format == "JPEG"


def test_jpeg_rejected_when_quality_drops():
    data = _encode(_noise(), "JPEG", quality=100)
    assert ci.compress_bytes(data, ".jpeg") is data


@pytest.mark.parametrize("suffix", [".gif", ".webp", ".svg"])
def test_other_formats_untouched(suffix):
    assert ci.compress_bytes(b"anything", suffix) == b"anything"


def test_animated_png_untouched():
    frames = [Image.new("RGB", (20, 20), c) for c in ("red", "blue")]
    data = _encode(frames[0], save_all=True, append_images=frames[1:])
    assert ci.compress_bytes(data, ".png") is data


def test_compress_file_and_skips(tmp_path, caplog):
    big = tmp_path / "big.png"
    big.write_bytes(_flat_png())
    small = tmp_path / "small.png"
    small.write_bytes(_flat_png(20, 20))
    noisy = tmp_path / "noisy.png"
    noisy.write_bytes(_encode(_noise(), optimize=True))
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not an image" * 100)
    text = tmp_path / "a.txt"
    text.write_text("x" * 5000)

    before = big.stat().st_size
    assert ci.compress_file(big, 1000) == (before, big.stat().st_size)
    assert ci.compress_file(small, 10**6) is None
    assert ci.compress_file(noisy, 0) is None
    assert ci.compress_file(text, 0) is None
    with caplog.at_level(logging.WARNING):
        assert ci.compress_file(broken, 0) is None
    assert "건너뜀" in caplog.text


def test_iter_images(tmp_path):
    (tmp_path / "d" / "e").mkdir(parents=True)
    for name in ("d/b.png", "d/e/a.JPG", "d/c.svg", "top.png"):
        (tmp_path / name).write_bytes(b"x")
    found = ci.iter_images([tmp_path / "d", tmp_path / "top.png", tmp_path / "missing.png"])
    assert [p.relative_to(tmp_path).as_posix() for p in found] == ["d/b.png", "d/e/a.JPG", "top.png"]


def test_main_logs_total(tmp_path, caplog):
    (tmp_path / "a.png").write_bytes(_flat_png())
    with caplog.at_level(logging.INFO):
        assert ci.main([str(tmp_path), "--min-kb", "0"]) == 0
    assert "감소" in caplog.text
    caplog.clear()
    with caplog.at_level(logging.INFO):
        assert ci.main([str(tmp_path), "--min-kb", "0"]) == 0  # 두 번째는 바뀌는 것이 없음
    assert "줄일 이미지가 없습니다." in caplog.text
