"""Sliced Optimal Transport."""

from concurrent.futures import ThreadPoolExecutor
from itertools import repeat

import numpy as np
from tqdm import tqdm


def _move(
    moved: np.ndarray,
    target: np.ndarray,
    d: np.ndarray,
    rng: np.random.Generator,
) -> np.ndarray:
    """Compute the displacement of each point along direction d.

    Args:
        moved (np.ndarray): The moved point cloud.
        target (np.ndarray): The target point cloud.
        d (np.ndarray): The direction vector.
        rng (np.random.Generator): The random number generator.

    Returns:
        np.ndarray: The displacement of each point along direction d.
    """
    proj = moved @ d

    # Shuffle before sort so ties are in random order. (to prevent "blocky" artifacts)
    perm = rng.permutation(len(proj))
    order = perm[np.argsort(proj[perm])]

    gap = np.empty_like(proj)
    gap[order] = np.sort(target @ d) - proj[order]
    return np.outer(gap, d)


def sliced_optimal_transport(
    source: np.ndarray,
    target: np.ndarray,
    iter: int = 100,
    batch_size: int = 1,
    verbose: bool = False,
    interpolate: float = 1.0,
    tol: float = 0.1,
    parallel: bool = True,
) -> np.ndarray:
    """Compute the sliced optimal transport between two point clouds.

    Args:
        source (np.ndarray): The source point cloud.
        target (np.ndarray): The target point cloud.
        iter (int): The number of iterations.
        batch_size (int): The batch size.
        verbose (bool): Whether to print progress (TQDM).
        interpolate (float): The interpolation factor.
        tol (float): The tolerance for convergence.
        parallel (bool): Whether to use parallel processing.

    Returns:
        np.ndarray: The sliced optimal transport matrix.

    Raises:
        ValueError: If the source and target point clouds have different shapes.
    """
    if source.shape != target.shape:
        raise ValueError("Source and target point clouds must have the same shape.")

    rng = np.random.default_rng(42)

    moved = source.copy()

    with ThreadPoolExecutor() as pool:
        for _ in tqdm(range(iter), disable=not verbose):
            # Random direction vectors of length 1
            directions = rng.normal(size=(batch_size, source.shape[1]))
            directions /= np.linalg.norm(directions, axis=1, keepdims=True)

            # one rng per thread
            rngs = rng.spawn(batch_size)

            run = pool.map if parallel else map
            moves = run(_move, repeat(moved), repeat(target), directions, rngs)
            moves_agg = sum(moves) / batch_size
            moved += moves_agg

            # RMS distance moved per point
            delta = np.sqrt(np.mean(np.sum(moves_agg**2, axis=1)))
            if delta < tol:
                break

    return (1 - interpolate) * source + interpolate * moved
