"""paper_tiles: 축소본을 언제 만들고, 언제 두고, 언제 다시 만드는지."""
import random
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

import paper_tiles as pt


def _figure(path: Path, size: tuple[int, int] = (1600, 800), seed: int = 1) -> Path:
    """잡음 위에 도형을 그린, PNG로는 큰 그림"""
    rnd = random.Random(seed)
    img = Image.frombytes("RGB", (size[0] // 4, size[1] // 4), rnd.randbytes(size[0] // 4 * (size[1] // 4) * 3))
    img = img.resize(size, Image.Resampling.BICUBIC)
    draw = ImageDraw.Draw(img)
    for _ in range(12):
        x, y = rnd.randrange(size[0]), rnd.randrange(size[1])
        draw.rectangle([x, y, x + size[0] // 5, y + size[1] // 5], fill=tuple(rnd.randbytes(3)))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path


def test_makes_smaller_webp_beside_the_original(tmp_path: Path) -> None:
    src = _figure(tmp_path / "2612.00001" / "fig1.png")
    before = src.read_bytes()
    size = pt.make_tile(src)
    tile = tmp_path / "2612.00001" / "fig1.png.webp"
    assert size == tile.stat().st_size < len(before)
    assert src.read_bytes() == before
    with Image.open(tile) as got:
        assert (got.format, got.size) == ("WEBP", (1200, 600))


def test_keeps_the_width_of_small_figures(tmp_path: Path) -> None:
    src = _figure(tmp_path / "fig1.png", (640, 400))
    assert pt.make_tile(src)
    with Image.open(pt.tile_path(src)) as got:
        assert got.size == (640, 400)


def test_second_run_changes_nothing(tmp_path: Path) -> None:
    src = _figure(tmp_path / "fig1.png")
    pt.make_tile(src)
    before = pt.tile_path(src).read_bytes()
    assert pt.make_tile(src) is None
    assert pt.tile_path(src).read_bytes() == before


def test_remakes_the_tile_when_the_figure_is_replaced(tmp_path: Path) -> None:
    src = _figure(tmp_path / "fig1.png", seed=1)
    pt.make_tile(src)
    before = pt.tile_path(src).read_bytes()
    _figure(src, seed=2)
    assert pt.make_tile(src)
    assert pt.tile_path(src).read_bytes() != before


def test_remakes_a_broken_tile(tmp_path: Path) -> None:
    src = _figure(tmp_path / "fig1.png")
    pt.tile_path(src).write_bytes(b"broken")
    assert pt.make_tile(src)


def test_no_tile_when_webp_would_be_larger(tmp_path: Path) -> None:
    src = tmp_path / "fig1.jpg"
    Image.frombytes("RGB", (300, 200), random.Random(4).randbytes(300 * 200 * 3)).save(src, quality=3)
    pt.tile_path(src).write_bytes(b"old figure")
    assert pt.make_tile(src) is None
    assert not pt.tile_path(src).exists()


def test_keeps_transparency(tmp_path: Path) -> None:
    src = tmp_path / "fig1.png"
    noise = Image.frombytes("RGBA", (300, 200), random.Random(3).randbytes(300 * 200 * 4))
    noise.save(src)
    assert pt.make_tile(src)
    with Image.open(pt.tile_path(src)) as got:
        assert got.mode == "RGBA"


@pytest.mark.parametrize("size, expected", [((1200, 10), (1200, 10)), ((2400, 1000), (1200, 500)), ((5000, 1), (1200, 1))])
def test_tile_size(size: tuple[int, int], expected: tuple[int, int]) -> None:
    assert pt.tile_size(size) == expected


def test_main_skips_broken_images_and_svg(tmp_path: Path) -> None:
    good = _figure(tmp_path / "a" / "fig1.png")
    (tmp_path / "a" / "fig2.png").write_bytes(b"not an image")
    (tmp_path / "a" / "fig3.svg").write_text("<svg/>")
    for _ in range(2):  # 두 번째 실행은 만들 것이 없다
        assert pt.main([str(tmp_path)]) == 0
        assert sorted(p.name for p in tmp_path.rglob("*.webp")) == [pt.tile_path(good).name]
