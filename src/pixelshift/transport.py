"""Sliced Optimal Transport."""

import numpy as np
from tqdm import tqdm


def sliced_optimal_transport(
    source: np.ndarray,
    target: np.ndarray,
    iter: int = 100,
    batch_size: int = 1,
    verbose: bool = False,
    interpolate: float = 1.0,
    noise: float = 0,
    tol: float = 1e-6,
) -> np.ndarray:
    """Compute the sliced optimal transport between two point clouds.

    Args:
        source (np.ndarray): The source point cloud.
        target (np.ndarray): The target point cloud.
        iter (int): The number of iterations.
        batch_size (int): The batch size.
        verbose (bool): Whether to print progress (TQDM).
        interpolate (float): The interpolation factor.
        noise (float): The noise factor to break ties.
        tol (float): The tolerance for convergence.

    Returns:
        np.ndarray: The sliced optimal transport matrix.

    Raises:
        ValueError: If the source and target point clouds have different shapes.
    """
    if source.shape != target.shape:
        raise ValueError("Source and target point clouds must have the same shape.")

    rng = np.random.default_rng(42)

    moved = source.copy() + rng.uniform(-noise, noise, source.shape)

    for _ in tqdm(range(iter), disable=not verbose):
        # Random direction vectors of length 1
        directions = rng.normal(size=(batch_size, source.shape[1]))
        directions /= np.linalg.norm(directions, axis=1, keepdims=True)

        moves_agg = np.zeros_like(moved)

        for d in directions:
            proj_moved = moved @ d
            proj_target = target @ d

            order_moved = np.argsort(proj_moved)
            order_target = np.argsort(proj_target)

            gap = proj_target[order_target] - proj_moved[order_moved]
            moves_agg[order_moved] += np.outer(gap, d)

        moves_agg /= batch_size
        moved += moves_agg

        # RMS distance moved per point
        delta = np.sqrt(np.mean(np.sum(moves_agg**2, axis=1)))
        if delta < tol:
            break

    return (1 - interpolate) * source + interpolate * moved
