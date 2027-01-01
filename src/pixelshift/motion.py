"""Find positions of points through time."""

from collections.abc import Iterator

import numpy as np
from scipy.spatial import cKDTree  # pyright: ignore[reportAttributeAccessIssue]

REACTION_TIME = 0.05  # how long a pixel takes to change its velocity
MIN_DIST = 1e-9  # avoids dividing by zero
LEAD = 1.8  # above 1, pixels go faster early and slow down toward the end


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

    Yields:
        np.ndarray: The positions of the pixels at each frame, shape (n, 2).

    Raises:
        ValueError: If n_frames is less than 2
    """
    if n_frames < 2:
        raise ValueError("n_frames must be at least 2")

    for f in range(n_frames):
        t = f / (n_frames - 1)

        s = _smoothstep(t) if smooth else t

        pos = start + (end - start) * s
        yield pos.copy()


def _push_force(pos: np.ndarray, radius: float, strength: float) -> np.ndarray:
    """Compute the acceleration that pushes close pixels apart.

    Args:
        pos (np.ndarray): Current positions, shape (n, 2).
        radius (float): Distance below which pixels push each other.
        strength (float): Size of the push when two pixels touch.

    Returns:
        np.ndarray: The acceleration of each pixel, shape (n, 2).
    """
    acc = np.zeros_like(pos)
    # The tree is used once, so a quicker build beats a tidier tree
    tree = cKDTree(pos, balanced_tree=False, compact_nodes=False)
    i, j = tree.query_pairs(radius, output_type="ndarray").T
    diff = pos[i] - pos[j]
    dist = np.linalg.norm(diff, axis=1, keepdims=True)
    dist = np.maximum(dist, MIN_DIST)

    size = strength * (1 - dist / radius)
    direction = diff / dist
    force = size * direction
    # Add up the pushes on each pixel: i gets +force, j gets -force (x then y)
    for axis in range(2):
        acc[:, axis] = np.bincount(i, force[:, axis], len(pos)) - np.bincount(
            j, force[:, axis], len(pos)
        )

    return acc


def _pull_force(
    pos: np.ndarray, vel: np.ndarray, end: np.ndarray, time_left: float, dt: float
) -> np.ndarray:
    """Compute the acceleration that steers pixels to arrive at end on time.

    Args:
        pos (np.ndarray): Current positions, shape (n, 2).
        vel (np.ndarray): Current velocities, shape (n, 2).
        end (np.ndarray): Target positions, shape (n, 2).
        time_left (float): Time until the pixels must arrive.
        dt (float): Length of one physics step.

    Returns:
        np.ndarray: The acceleration of each pixel, shape (n, 2).
    """
    # The dt term makes the last step cover exactly the distance left.
    wanted_vel = LEAD * (end - pos) / (time_left + (LEAD - 1) * dt)

    # React faster near the end, but never within less than one step.
    reaction = max(dt, min(REACTION_TIME, time_left / 3))
    return (wanted_vel - vel) / reaction


def fluid_paths(
    start: np.ndarray,
    end: np.ndarray,
    n_frames: int,
    substeps: int = 3,
    radius: float = 2.0,
    strength: float = 125.0,
) -> Iterator[np.ndarray]:
    """Move pixels from start to end while close pixels push each other apart.

    Args:
        start (np.ndarray): Starting positions, shape (n, 2).
        end (np.ndarray): Target positions, shape (n, 2).
        n_frames (int): The number of frames to generate.
        substeps (int): Physics steps per frame.
        radius (float): Distance below which pixels push each other.
        strength (float): Size of the push when two pixels touch.

    Yields:
        np.ndarray: The positions of the pixels at each frame, shape (n, 2).

    Raises:
        ValueError: If n_frames is less than 2.
    """
    if n_frames < 2:
        raise ValueError("n_frames must be at least 2")

    pos = start.copy()
    vel = np.zeros_like(pos)

    total = substeps * (n_frames - 1)
    dt = 1 / total

    yield pos.copy()
    for step in range(total):
        time_left = (total - step) * dt

        # Fade the push so that pixels can settle at the end.
        vel += time_left * _push_force(pos, radius, strength) * dt
        # Pull goes last so that the final step lands exactly on end.
        vel += _pull_force(pos, vel, end, time_left, dt) * dt
        pos += vel * dt

        if (step + 1) % substeps == 0:
            yield pos.copy()
