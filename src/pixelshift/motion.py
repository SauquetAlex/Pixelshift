"""Find positions of points through time."""

from collections.abc import Iterator

import numpy as np


def endpoints(taken_by: np.ndarray, size: int) -> tuple[np.ndarray, np.ndarray]:
    """Convert the results of match into endpoints on the image.

    Args:
        taken_by (np.ndarray): A 1D array of length size^2, where taken_by[i] is the
            index of the pixel that moved to position i.
        size (int): The size of the square grid

    Returns:
        tuple[np.ndarray, np.ndarray]: A tuple of two 2D arrays, the start and end
        positions of each pixel

    Raises:
        ValueError: If taken_by is not a square array of size x size
    """
    n = len(taken_by)
    if n != size**2:
        raise ValueError("taken_by must be a square array of size x size")

    spots = np.arange(n)
    rows = spots // size
    cols = spots % size
    start = np.column_stack((rows, cols)).astype(float)

    dest = np.zeros(n, dtype=int)
    dest[taken_by] = np.arange(n)

    rows = dest // size
    cols = dest % size

    end = np.column_stack((rows, cols)).astype(float)

    return (start, end)


def _smoothstep(t: float) -> float:
    return 3 * t**2 - 2 * t**3


def straight_paths(
    start: np.ndarray,
    end: np.ndarray,
    n_frames: int,
    smooth: bool = True,
) -> Iterator[np.ndarray]:
    """Generate straight paths between start and end points.

    Args:
        start (np.ndarray): The starting position of each pixel
        end (np.ndarray): The ending position of each pixel
        n_frames (int): The number of frames to generate
        smooth (bool, optional): Whether to use a smoothstep function. Defaults to True.

    Returns:
        Iterator[np.ndarray]: An iterator of 2D arrays representing the path of each pixel

    Raises:
        ValueError: If n_frames is less than 2
    """
    if n_frames < 2:
        raise ValueError("n_frames must be at least 2")

    for f in range(n_frames):
        t = f / (n_frames - 1)

        s = _smoothstep(t) if smooth else t

        pos = start + (end - start) * s
        yield pos
