import numpy as np
import pytest

from pixelshift.motion import endpoints, straight_paths


def test_end_positions():
    start, end = endpoints(np.array([2, 0, 3, 1]), size=2)

    assert start.tolist() == [[0, 0], [0, 1], [1, 0], [1, 1]]
    assert end.tolist() == [[0, 1], [1, 1], [0, 0], [1, 0]]
    assert start.dtype == float
    assert end.dtype == float


def test_end_positions_wrong_size():
    with pytest.raises(ValueError):
        endpoints(np.array([2, 0, 3, 1]), size=3)


def test_straight_paths():
    start, end = endpoints(np.array([2, 0, 3, 1]), size=2)
    frames = list(straight_paths(start, end, n_frames=5))

    assert len(frames) == 5
    np.testing.assert_allclose(frames[0], start)
    np.testing.assert_allclose(frames[2], (start + end) / 2)
    np.testing.assert_allclose(frames[4], end)

    # Pixel 0 moves right from col 0 to col 1, so its col is s
    cols = [frame[0, 1] for frame in frames]
    np.testing.assert_allclose(cols, [0, 0.15625, 0.5, 0.84375, 1])


def test_straight_paths_too_few_frames():
    start, end = endpoints(np.array([2, 0, 3, 1]), size=2)
    with pytest.raises(ValueError):
        list(straight_paths(start, end, n_frames=1))
