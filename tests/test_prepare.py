import numpy as np
import pytest
from PIL import Image
from utils import N, make_points

from pixelshift.prepare import load_image


def test_shape(tmp_path):
    source, target = make_points(tmp_path, lam=0.5)
    assert source.shape == (N**2, 5)
    assert target.shape == (N**2, 5)


def test_colors_in_range(tmp_path):
    for points in make_points(tmp_path, lam=0.5):
        colors = points[:, :3]
        assert colors.min() >= 0
        assert colors.max() <= 255


def test_positions_range(tmp_path):
    lam = 0.5
    for points in make_points(tmp_path, lam=lam):
        positions = points[:, 3:]
        assert positions.min() == 0
        assert positions.max() == pytest.approx(255 * lam)


def test_lam_zero_positions_are_zero(tmp_path):
    for points in make_points(tmp_path, lam=0.0):
        assert np.all(points[:, 3:] == 0)


def test_tall_image_is_cropped_not_stretched(tmp_path):
    # 30 wide, 90 tall: red top, green middle, blue bottom.
    # The center 30x30 crop (rows 30-60) sits well inside the green band.
    pixels = np.zeros((90, 30, 3), dtype=np.uint8)
    pixels[:15, :, 0] = 255
    pixels[15:75, :, 1] = 255
    pixels[75:, :, 2] = 255
    path = tmp_path / "tall.png"
    Image.fromarray(pixels).save(path)

    img = load_image(path, size=N)

    assert img.shape == (N, N, 3)
    # Center crop keeps only the green band; stretching would bring in red and blue.
    assert np.all(img == [0, 255, 0])
