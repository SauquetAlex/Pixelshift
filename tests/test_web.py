import io
from pathlib import Path

import pytest
from PIL import Image

from pixelshift.web import run

ROOT = Path(__file__).parents[1]
SOURCE = (ROOT / "imgs/lion.png").read_bytes()
TARGET = (ROOT / "imgs/space.png").read_bytes()


@pytest.mark.parametrize("mode", ["rearrange", "recolor"])
def test_run_returns_gif(mode):
    data = run(SOURCE, TARGET, mode=mode, size=32, n_frames=5)

    # Saved so that the result can be checked by eye
    outputs = ROOT / "outputs"
    outputs.mkdir(exist_ok=True)
    (outputs / f"test_{mode}.gif").write_bytes(data)

    with Image.open(io.BytesIO(data)) as gif:
        assert gif.format == "GIF"
        assert gif.n_frames > 1


@pytest.mark.parametrize("mode", ["rearrange", "recolor"])
def test_run_returns_png(mode):
    data = run(SOURCE, TARGET, mode=mode, size=32, animated=False)

    with Image.open(io.BytesIO(data)) as img:
        assert img.format == "PNG"
        assert img.size == (32, 32)


def test_run_unknown_mode():
    with pytest.raises(ValueError):
        run(SOURCE, TARGET, mode="nope")


def test_run_boomerang_adds_frames():
    forward = run(SOURCE, TARGET, size=16, n_frames=5, boomerang=False)
    boomerang = run(SOURCE, TARGET, size=16, n_frames=5, boomerang=True)

    with Image.open(io.BytesIO(forward)) as a, Image.open(io.BytesIO(boomerang)) as b:
        assert b.n_frames > a.n_frames


def test_run_scale_sets_gif_size():
    data = run(SOURCE, TARGET, size=16, n_frames=3, scale=2)

    with Image.open(io.BytesIO(data)) as gif:
        assert gif.size == (32, 32)
