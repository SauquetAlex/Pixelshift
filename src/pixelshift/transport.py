"""Sliced Optimal Transport."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from itertools import repeat

import numpy as np
from scipy.spatial.distance import cdist
from tqdm import tqdm

SEED = 42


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
    parallel: bool = False,
    progress: Callable[[str, float], None] | None = None,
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
        progress (Callable[[str, float], None] | None): Function to call with updates,
                    as progress(stage, fraction), where fraction goes from 0 to 1.

    Returns:
        np.ndarray: The sliced optimal transport matrix.

    Raises:
        ValueError: If the source and target point clouds have different shapes.
    """
    if source.shape != target.shape:
        raise ValueError("Source and target point clouds must have the same shape.")

    rng = np.random.default_rng(SEED)

    moved = source.copy()

    with ThreadPoolExecutor() as pool:
        for step in tqdm(range(iter), desc="Transport", disable=not verbose):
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

            if progress:
                progress("Transport", (step + 1) / iter)

    if progress:
        progress("Transport", 1.0)

    return (1 - interpolate) * source + interpolate * moved


def sinkhorn_optimal_transport(
    source: np.ndarray,
    target: np.ndarray,
    iter: int = 100,
    epsilon: float = 0.01,
    verbose: bool = False,
    interpolate: float = 1.0,
    tol: float = 1e-3,
) -> np.ndarray:
    """Move source points to target using Sinkhorn-Knopp algorithm.

    Read more at https://michielstock.github.io/blog/posts/2017/2017-11-5-OptimalTransport/#an-elegant-algorithm-for-sinkhorn-distances.

    Args:
        source (np.ndarray): The source point cloud.
        target (np.ndarray): The target point cloud.
        iter (int, optional): The number of iterations to run.
        epsilon (float, optional): The regularization parameter.
        verbose (bool, optional): Whether to print progress.
        interpolate (float, optional): The interpolation factor.
        tol (float, optional): The tolerance for convergence.

    Returns:
        np.ndarray: The moved source point cloud.

    Raises:
        ValueError: If source and target do not have the same number of points.
    """
    n, m = len(source), len(target)
    if n != m:
        raise ValueError("source and target must have the same number of points")
    if n == 0:
        return source

    source_mass = np.ones(n) / n
    target_mass = np.ones(m) / m

    cost = cdist(source, target, "sqeuclidean")
    closeness = np.exp(-cost / (epsilon * cost.mean()))

    # Alternate between fixing the row totals and the column totals
    row_scale = np.ones(n)
    col_scale = np.ones(m)
    for _ in tqdm(range(iter), disable=not verbose):
        row_scale = source_mass / (closeness @ col_scale)
        col_scale = target_mass / (closeness.T @ row_scale)

        row_totals = row_scale * (closeness @ col_scale)
        if np.max(np.abs(row_totals - source_mass)) < tol * source_mass[0]:
            break

    # plan[i, j] is how much of source i goes to target j
    plan = row_scale[:, None] * closeness * col_scale[None, :]

    # Send each point to the weighted average of its targets
    moved = (plan @ target) / plan.sum(axis=1, keepdims=True)

    if not np.isfinite(moved).all():
        raise ValueError("Sinkhorn broke down: raise epsilon or remove outliers.")

    return (1 - interpolate) * source + interpolate * moved
