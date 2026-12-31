"""Gets actual point matches from the OT solution."""

from collections.abc import Callable

import numpy as np
from scipy.spatial import cKDTree  # pyright: ignore[reportAttributeAccessIssue]
from tqdm import tqdm


def _propose(points, wishes, wish_dist, taken_by, k):
    n = len(points)
    wish_idx = np.zeros(n, dtype=int)
    proposing = np.full(n, True, dtype=bool)
    placed = np.full(n, False, dtype=bool)
    while proposing.any():
        # Each point asks for current wish
        p = np.where(proposing)[0]
        target = wishes[p, wish_idx[p]]
        dist = wish_dist[p, wish_idx[p]]

        # Skip wishes already taken
        taken = taken_by[target] != -1
        wish_idx[p] = wish_idx[p] + 1

        # keep only entries of p, target, dist where not taken
        p = p[~taken]
        target = target[~taken]
        dist = dist[~taken]

        # Closest target points
        order = np.lexsort((dist, target))
        _, first = np.unique(target[order], return_index=True)
        win = order[first]

        # Winners take target
        taken_by[target[win]] = points[p[win]]
        placed[p[win]] = True

        proposing = ~placed & (wish_idx < k)

    return points[~placed]


def match(
    desired: np.ndarray,
    target: np.ndarray,
    k: int = 16,
    verbose: bool = False,
    parallel: bool = False,
    progress: Callable[[str, float], None] | None = None,
) -> np.ndarray:
    """Give every source point a match from the target according to the OT solution.

    Args:
        desired (np.ndarray): The source points.
        target (np.ndarray): The target points.
        k (int): The number of nearest neighbors to consider.
        verbose (bool): Whether to display a progress bar.
        parallel (bool): Whether to use parallel processing.
        progress (Callable[[str, float], None] | None): Function to call with updates,
            as progress(stage, fraction), where fraction goes from 0 to 1.

    Returns:
        np.ndarray: The matched points. Which source point is matched to the j'th target
            point.

    Raises:
        ValueError: If `desired` and `target` do not have the same length.
    """
    if len(desired) != len(target):
        raise ValueError("desired and target must have the same length")
    if len(desired) == 0:
        return np.empty(0, dtype=int)

    taken_by = np.full(len(target), -1, dtype=int)
    unmatched = np.arange(len(desired))

    bar = tqdm(total=len(unmatched), desc="Matching", disable=not verbose)
    while len(unmatched) > 0:
        free = np.flatnonzero(taken_by == -1)
        curr_k = min(k, len(free))
        tree = cKDTree(target[free])
        wish_dist, wishes = tree.query(
            desired[unmatched], k=curr_k, workers=-1 if parallel else 1
        )

        wish_dist = wish_dist.reshape(-1, curr_k)
        wishes = wishes.reshape(-1, curr_k)
        wishes = free[wishes]

        before = len(unmatched)
        unmatched = _propose(
            points=unmatched,
            wishes=wishes,
            wish_dist=wish_dist,
            taken_by=taken_by,
            k=curr_k,
        )
        bar.update(before - len(unmatched))
        if progress:
            progress("Matching", 1 - len(unmatched) / len(desired))

    bar.close()

    return taken_by
